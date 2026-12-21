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

function editable(revision: string, text: string): IncidentReport {
  return { ...report, revision, confirmed: false, sections: [
    { id: 'overview', title: 'Details', rows: [
      { field: 'description', label: 'Narrative', value: text, provenance: 'user' },
    ] },
  ] };
}

async function startConflict() {
  const onChange = vi.fn();
  const save = vi.spyOn(reportService, 'save')
    .mockRejectedValueOnce(new ApiError('Changed', { status: 409 }))
    .mockResolvedValue(editable('final', 'My update'));
  render(<ReportPreviewDialog open report={editable('old', 'Original')} onChange={onChange}
    onClose={vi.fn()} onDeleted={vi.fn()} />);
  fireEvent.click(screen.getByText('Edit draft'));
  fireEvent.change(screen.getByLabelText('Narrative'), {target: {value: 'My update'}});
  fireEvent.click(screen.getByText('Save draft'));
  fireEvent.click(await screen.findByText('Review latest version'));
  return { onChange, save };
}

it('lets the user keep the other tab’s value without writing again', async () => {
  const latest = editable('new', 'Saved elsewhere');
  vi.spyOn(reportService, 'get').mockResolvedValue(latest);
  const { save, onChange } = await startConflict();
  fireEvent.click(await screen.findByText('Use saved value'));
  expect(screen.getByLabelText('Narrative')).toHaveValue('Saved elsewhere');
  fireEvent.click(screen.getByText('Done'));
  expect(onChange).toHaveBeenCalledWith(latest);
  expect(save).toHaveBeenCalledTimes(1);
});

it('preserves unsaved text through incident refresh and uses the new revision', async () => {
  const refreshed = editable('refreshed', 'Latest incident description');
  vi.spyOn(reportService, 'get').mockResolvedValue(stale);
  vi.spyOn(reportService, 'refresh').mockResolvedValue(refreshed);
  const { save, onChange } = await startConflict();
  fireEvent.click(await screen.findByLabelText(/Keep draft.*Gmail/));
  fireEvent.click(screen.getByText('Update draft'));
  expect(await screen.findByText('Latest incident description')).toBeVisible();
  expect(screen.getByLabelText('Narrative')).toHaveValue('My update');
  expect(screen.getByText('Save draft')).toBeDisabled();
  expect(onChange).not.toHaveBeenCalled();
  fireEvent.click(screen.getByText('Keep my text'));
  fireEvent.click(screen.getByText('Save draft'));
  await waitFor(() => expect(save).toHaveBeenLastCalledWith(refreshed, {description:'My update'}));
});

it('keeps edits available after a failed comparison request', async () => {
  vi.spyOn(reportService, 'get').mockRejectedValueOnce(new Error('offline'))
    .mockResolvedValueOnce(editable('new', 'Saved elsewhere'));
  const { save } = await startConflict();
  expect(await screen.findByText(/Could not finish/)).toBeVisible();
  expect(screen.getByLabelText('Narrative')).toHaveValue('My update');
  fireEvent.click(screen.getByText('Review latest version'));
  expect(await screen.findByText('Saved elsewhere')).toBeVisible();
  expect(save).toHaveBeenCalledTimes(1);
});

it('avoids a redundant save when the other tab saved identical text', async () => {
  const latest = editable('new', 'My update');
  vi.spyOn(reportService, 'get').mockResolvedValue(latest);
  const { save, onChange } = await startConflict();
  fireEvent.click(await screen.findByText('Done'));
  expect(onChange).toHaveBeenCalledWith(latest);
  expect(save).toHaveBeenCalledTimes(1);
});
