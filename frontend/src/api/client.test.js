import { describe, expect, it } from 'vitest';
import { errorMessage } from './client.js';

describe('errorMessage', () => {
  it('does not expose an HTML error page', () => {
    expect(errorMessage({ response: { data: '<!DOCTYPE html><html><body>Server error</body></html>' } }, 'Save failed.')).toBe('Save failed.');
  });
});
