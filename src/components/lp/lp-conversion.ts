/** Conversion labels are trusted deployment configuration, never search terms or URL inputs. */
export function canFireLpConversion(receipt: { leadId: string; pending: boolean; internal: boolean }, sendTo: string) {
  return Boolean(receipt.leadId && receipt.pending && !receipt.internal && /^AW-\d+\/[A-Za-z0-9_-]+$/.test(sendTo));
}