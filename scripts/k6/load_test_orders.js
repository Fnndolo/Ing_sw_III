import http from 'k6/http';
import { check, group, sleep } from 'k6';

const BASE_URL = __ENV.BASE_URL || 'http://localhost:8000';
const TENANTS = ['tienda-cali-01', 'calzado-sur-02', 'repuestos-norte-03'];

export const options = {
  scenarios: {
    constant_load: {
      executor: 'ramping-vus',
      startVUs: 10,
      stages: [
        { duration: '1m', target: 150 },
        { duration: '3m', target: 150 },
        { duration: '1m', target: 0 },
      ],
      gracefulRampDown: '15s',
    },
    spike_traffic: {
      executor: 'ramping-vus',
      startTime: '5m15s',
      startVUs: 10,
      stages: [
        { duration: '30s', target: 300 },
        { duration: '1m', target: 300 },
        { duration: '30s', target: 0 },
      ],
      gracefulRampDown: '15s',
    },
  },
  thresholds: {
    http_req_duration: ['p(95)<500', 'p(99)<900'],
    http_req_failed: ['rate<0.01'],
    'http_req_duration{endpoint:public_tracking}': ['p(95)<50'],
  },
};

export default function () {
  const tenantId = TENANTS[__VU % TENANTS.length];
  const headers = {
    'Content-Type': 'application/json',
    'X-Tenant-ID': tenantId,
  };

  let createdOrderId = null;
  let trackingCode = null;

  group('Create and query tenant order', () => {
    const payload = JSON.stringify({
      recipient_name: `Cliente K6 VU-${__VU}`,
      recipient_phone: '3105551234',
      street: `Calle ${(__VU % 80) + 1} # 15-20`,
      city: 'Cali',
      neighborhood: 'San Fernando',
      package_description: 'Paquete prueba de carga K6',
      weight_kg: 1.5,
    });

    const createRes = http.post(`${BASE_URL}/api/v1/orders`, payload, {
      headers,
      tags: { endpoint: 'create_order' },
    });

    const createdOk = check(createRes, {
      'POST /orders status 201': (r) => r.status === 201,
      'POST /orders returns tracking_code': (r) => Boolean(r.json('tracking_code')),
    });

    if (createdOk) {
      createdOrderId = createRes.json('id');
      trackingCode = createRes.json('tracking_code');
    }

    const listRes = http.get(`${BASE_URL}/api/v1/orders?limit=20`, {
      headers,
      tags: { endpoint: 'list_orders' },
    });

    check(listRes, {
      'GET /orders status 200': (r) => r.status === 200,
    });
  });

  if (createdOrderId && trackingCode) {
    group('Waybill QR and public tracking', () => {
      const waybillRes = http.get(`${BASE_URL}/api/v1/orders/${createdOrderId}/waybill`, {
        headers,
        tags: { endpoint: 'waybill_qr' },
      });

      check(waybillRes, {
        'GET /waybill status 200': (r) => r.status === 200,
        'GET /waybill contains svg': (r) => String(r.json('qr_svg') || '').includes('<svg'),
      });

      const trackRes = http.get(`${BASE_URL}/api/v1/public/track/${trackingCode}`, {
        tags: { endpoint: 'public_tracking' },
      });

      check(trackRes, {
        'GET /public/track status 200': (r) => r.status === 200,
      });
    });
  }

  sleep(0.5);
}
