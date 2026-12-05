function wordFrequency(text) {
  const counts = {};
  for (const word of text.toLowerCase().split(/\s+/)) {
    if (!word) continue;
    counts[word] = (counts[word] || 0) + 1;
  }
  return counts;
}

function topWords(text, n) {
  const counts = wordFrequency(text);
  return Object.entries(counts)
    .sort((a, b) => b[1] - a[1])
    .slice(0, n);
}

module.exports = { wordFrequency, topWords };
