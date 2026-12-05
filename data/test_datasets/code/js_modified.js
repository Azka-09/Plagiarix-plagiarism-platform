const tally = (input) => {
  const freq = {};
  for (const token of input.toLowerCase().split(/\s+/)) {
    if (!token) continue;
    freq[token] = (freq[token] || 0) + 1;
  }
  return freq;
};

function mostCommon(input, limit) {
  const freq = tally(input);
  return Object.entries(freq).sort((x, y) => y[1] - x[1]).slice(0, limit);
}

module.exports = { tally, mostCommon };
