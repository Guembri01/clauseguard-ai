/** Shared formatting utilities. */

/** Convert snake_case or kebab-case strings to Title Case labels. */
export const formatLabel = (s: string): string =>
  s.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase());

/** Format a number as USD currency. */
export const formatCurrency = (n: number): string =>
  new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' }).format(n);
