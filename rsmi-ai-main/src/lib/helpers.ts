export function tryParse(metadata?: string | null): Record<string, string> | undefined {
  if (!metadata) return undefined
  try {
    return JSON.parse(metadata)
  } catch {
    // ignore
  }
}
