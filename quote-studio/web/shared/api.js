// Thin JSON client for the Quote Studio backend.

async function call(method, path, body) {
  const r = await fetch(path, {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  let data = null;
  try { data = await r.json(); } catch { /* empty */ }
  if (!r.ok) {
    const e = new Error((data && data.error) || `Request failed (${r.status})`);
    e.status = r.status; e.data = data;
    throw e;
  }
  return data;
}

export const api = {
  health: () => call('GET', '/api/health'),
  catalog: () => call('GET', '/api/catalog'),
  makers: () => call('GET', '/api/makers'),
  makerCreate: (name) => call('POST', '/api/makers', { name }),
  maker: (id) => call('GET', `/api/makers/${id}`),
  makerSave: (id, data) => call('PUT', `/api/makers/${id}`, { data }),
  makerQuotes: (id) => call('GET', `/api/makers/${id}/quotes`),
  gradesSheet: (id, grades) => call('POST', `/api/makers/${id}/grades/sheet`, { grades }),
  gradesRead: (id, name, file, current) => call('POST', `/api/makers/${id}/grades/read`, { name, file, current }),
  calibrate: (id, body) => call('POST', `/api/makers/${id}/calibrate`, body),
  price: (body) => call('POST', '/api/price', body),
  briefCreate: (session, maker) => call('POST', '/api/briefs', { session, maker }),
  brief: (id) => call('GET', `/api/briefs/${id}`),
  briefPatch: (id, body) => call('PATCH', `/api/briefs/${id}`, body),
  chat: (id, body) => call('POST', `/api/briefs/${id}/chat`, body),
  submit: (id) => call('POST', `/api/briefs/${id}/submit`),
  config: (id) => call('GET', `/api/briefs/${id}/config`),
  configSet: (id, key, value) => call('POST', `/api/briefs/${id}/config`, { key, value }),
  preview: (id, action) => call('POST', `/api/briefs/${id}/preview`, { action }),
  quoteAction: (id, body) => call('POST', `/api/quotes/${id}/action`, body),
  console: () => call('GET', '/api/console'),
};
