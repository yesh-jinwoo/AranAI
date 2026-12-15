import { render } from '@testing-library/react';
import { expect, it } from 'vitest';
import { ExternalLink } from './ExternalLink';

it('keeps unsafe citation schemes inert and isolates official external links', () => {
  const { container, rerender } = render(<ExternalLink href="  JaVaScRiPt:void(0)">Source</ExternalLink>);
  expect(container.querySelector('a')?.hasAttribute('href')).toBe(false);
  rerender(<ExternalLink href="data:text/plain,example">Source</ExternalLink>);
  expect(container.querySelector('a')?.hasAttribute('href')).toBe(false);
  rerender(<ExternalLink href="https://cybercrime.gov.in/">Source</ExternalLink>);
  const link = container.querySelector('a');
  expect(link?.getAttribute('href')).toBe('https://cybercrime.gov.in/');
  expect(link?.rel).toContain('noopener');
});
