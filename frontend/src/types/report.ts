import type { EvidenceItem } from './evidence';
import type { Provenance } from './incident';

export interface ReportRow {
  label: string;
  value: string;
  provenance: Provenance;
}

export interface ReportSection {
  id: string;
  title: string;
  rows: ReportRow[];
}

export interface IncidentReport {
  incidentId: string;
  reference: string;
  generatedAt: string;
  statusLabel: string;
  categoryLabel: string;
  sections: ReportSection[];
  recommendations: string[];
  evidence: EvidenceItem[];
  disclaimer: string;
}

export const REPORT_DISCLAIMER =
  'This document was generated with the assistance of the ARAN AI reporting tool to help the reporter organise information. It is not an official government document and it has not been submitted to any authority. Information marked as an AI suggestion was proposed by the assistant and should be reviewed by the reporter.';
