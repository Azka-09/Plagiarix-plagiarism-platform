export const CODE_EXTENSIONS = new Set([".py", ".java", ".c", ".h", ".cpp", ".cc", ".cxx", ".hpp", ".js", ".jsx", ".mjs", ".ts", ".go"]);

export const extensionOf = (name: string) => (name.includes(".") ? name.slice(name.lastIndexOf(".")).toLowerCase() : "");

export function validateFiles(incoming: File[], existing: File[], accept: string[], maxFiles: number, maxMb: number) {
  const accepted: File[] = [];
  const problems: string[] = [];
  for (const file of incoming) {
    const ext = extensionOf(file.name);
    if (!accept.includes(ext)) problems.push(`${file.name}: unsupported type ${ext || "(none)"}`);
    else if (file.size === 0) problems.push(`${file.name}: file is empty`);
    else if (file.size > maxMb * 1024 * 1024) problems.push(`${file.name}: larger than ${maxMb} MB`);
    else if ([...existing, ...accepted].some((f) => f.name === file.name && f.size === file.size))
      problems.push(`${file.name}: already added`);
    else accepted.push(file);
  }
  const room = Math.max(0, maxFiles - existing.length);
  if (accepted.length > room) problems.push(`At most ${maxFiles} files per analysis.`);
  return { accepted: accepted.slice(0, room), problems };
}
