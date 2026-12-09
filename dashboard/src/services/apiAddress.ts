const defaultBase = "http://127.0.0.1:8765"

export function localApiOrigin(base = defaultBase) {
  const match = /^http:\/\/127\.0\.0\.1:([1-9]\d{0,4})\/?$/.exec(base)
  if (!match || match[0] !== base || Number(match[1]) > 65535) return undefined
  return `http://127.0.0.1:${match[1]}`
}
