import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { ReportPreviewDialog } from '@/features/report/ReportPreviewDialog';
import { ApiError } from '@/lib/errors';
import { reportService } from '@/services/reportService';
import type { IncidentReport } from '@/types/report';

const report: IncidentReport = {
  incidentId: 'synthetic', revision: 'old', reference: 'ARAN-test',
  confirmed: true, generatedAt: '2026-12-20T10:00:00Z', statusLabel: 'Confirmed',
  categoryLabel: 'Test report', sections: [], recommendations: [], evidence: [], disclaimer: '',
};
const stale: IncidentReport = {
  ...report, sourceChanged: true,
  refresh: {
    sourceVersion: 3, attachmentsChanged: true,
    differences: [{ field: 'platform', label: 'Platform',
      saved: { value: 'Gmail', suggested: false },
      latest: { value: 'Outlook', suggested: true } }],
  },
};

afterEach(() => vi.restoreAllMocks());

it('requires an explicit selection and sends decisions without field values', async () => {
  const updated = { ...report, revision: 'next', confirmed: false };
  const refresh = vi.spyOn(reportService, 'refresh').mockResolvedValue(updated);
  const onChange = vi.fn();
  render(<ReportPreviewDialog open report={stale} onClose={vi.fn()} onDeleted={vi.fn()} onChange={onChange} />);
  expect(screen.queryByText('Save as PDF')).toBeNull();
  expect(screen.queryByText('Confirm reviewed report')).toBeNull();
  expect(screen.getByText(/replace attachment references/)).toBeInTheDocument();
  const update = screen.getByRole('button', { name: 'Update draft' });
  expect(update).toBeDisabled();
  fireEvent.click(screen.getByLabelText(/Use latest.*Outlook.*suggestion only/));
  expect(update).toBeEnabled();
  fireEvent.click(screen.getByLabelText(/Keep draft.*Gmail/));
  fireEvent.click(update);
  await waitFor(() => expect(onChange).toHaveBeenCalledWith(updated));
  expect(refresh).toHaveBeenCalledWith(stale, { platform: 'keep' });
});

it('checks for changes in another tab before printing', async () => {
  vi.spyOn(reportService, 'get').mockResolvedValue(stale);
  const print = vi.spyOn(window, 'print').mockImplementation(() => {});
  const onChange = vi.fn();
  render(<ReportPreviewDialog open report={report} onClose={vi.fn()} onDeleted={vi.fn()} onChange={onChange} />);
  fireEvent.click(screen.getByText('Save as PDF'));
  await waitFor(() => expect(onChange).toHaveBeenCalledWith(stale));
  expect(print).not.toHaveBeenCalled();
});

it('discards comparison choices on conflict without retrying the update', async () => {
  const refresh = vi.spyOn(reportService, 'refresh').mockRejectedValue(new ApiError('Changed', { status: 409 }));
  vi.spyOn(reportService, 'get').mockResolvedValue(stale);
  const onChange = vi.fn();
  render(<ReportPreviewDialog open report={stale} onClose={vi.fn()} onDeleted={vi.fn()} onChange={onChange} />);
  fireEvent.click(screen.getByLabelText(/Keep draft.*Gmail/));
  fireEvent.click(screen.getByText('Update draft'));
  await waitFor(() => expect(onChange).toHaveBeenCalledWith(stale));
  expect(screen.getByText('Update draft')).toBeDisabled();
  expect(refresh).toHaveBeenCalledTimes(1);
});

it('retains unsaved text when another tab changes a draft', async () => {
  vi.spyOn(reportService, 'save').mockRejectedValue(new ApiError('Changed', { status: 409 }));
  const onChange = vi.fn();
  render(<ReportPreviewDialog open report={{...report, confirmed:false, sections:[
    { id:'overview', title:'Details', rows:[{ field:'description', label:'Narrative', value:'Original', provenance:'user' }] }
  ]}} onClose={vi.fn()} onDeleted={vi.fn()} onChange={onChange} />);
  fireEvent.click(screen.getByText('Edit draft'));
  fireEvent.change(screen.getByLabelText('Narrative'), {target: {value:'Unsaved update'}});
  fireEvent.click(screen.getByText('Save draft'));
  expect(await screen.findByText(/unsaved text is still here/)).toBeInTheDocument();
  expect(screen.getByLabelText('Narrative')).toHaveValue('Unsaved update');
  expect(onChange).not.toHaveBeenCalled();
});
