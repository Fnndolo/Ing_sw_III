import http from 'k6/http';
import { check, sleep } from 'k6';

const BASE_URL = __ENV.BASE_URL || 'http://localhost:8000';

export const options = {
  vus: 5,
  duration: '20s',
  thresholds: {
    http_req_duration: ['p(95)<250'],
    http_req_failed: ['rate<0.01'],
  },
};

export default function () {
  const healthRes = http.get(`${BASE_URL}/api/v1/health`);
  check(healthRes, {
    'healthcheck 200': (r) => r.status === 200,
  });

  const payload = JSON.stringify({
    recipient_name: 'Smoke Test User',
    recipient_phone: '3001112233',
    street: 'Avenida 6N # 24-10',
    city: 'Cali',
    package_description: 'Caja pequeña smoke test',
    weight_kg: 0.8,
  });

  const createRes = http.post(`${BASE_URL}/api/v1/orders`, payload, {
    headers: {
      'Content-Type': 'application/json',
      'X-Tenant-ID': 'smoke-tenant-01',
    },
  });

  check(createRes, {
    'order created 201': (r) => r.status === 201,
  });

  sleep(0.3);
}
