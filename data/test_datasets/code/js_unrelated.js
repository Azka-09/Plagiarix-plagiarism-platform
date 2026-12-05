async function fetchUsers(api) {
  const response = await api.get('/users');
  if (response.status !== 200) {
    throw new Error('Request failed');
  }
  return response.data.filter((user) => user.active).map((user) => user.email);
}

module.exports = { fetchUsers };
