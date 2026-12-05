import { lazy, Suspense } from 'react';
import { Navigate, Route, Routes, useParams } from 'react-router-dom';
import { RequireRole } from './auth/RequireRole';
import { PageLoader } from './components/ui/Feedback';

const LandingPage = lazy(() => import('./pages/landing/LandingPage'));
const LoginPage = lazy(() => import('./pages/auth/LoginPage'));
const RegisterPage = lazy(() => import('./pages/auth/RegisterPage'));
const TrackingPage = lazy(() => import('./pages/tracking/TrackingPage'));
const NotFoundPage = lazy(() => import('./pages/NotFoundPage'));

const ConsoleLayout = lazy(() => import('./layouts/ConsoleLayout'));
const DashboardPage = lazy(() => import('./pages/console/DashboardPage'));
const OrdersPage = lazy(() => import('./pages/console/OrdersPage'));
const OrderDetailPage = lazy(() => import('./pages/console/OrderDetailPage'));
const CouriersPage = lazy(() => import('./pages/console/CouriersPage'));
const SettingsPage = lazy(() => import('./pages/console/SettingsPage'));

const CourierLayout = lazy(() => import('./layouts/CourierLayout'));
const CourierHomePage = lazy(() => import('./pages/courier/CourierHomePage'));
const CourierOrderPage = lazy(() => import('./pages/courier/CourierOrderPage'));
const CourierScanPage = lazy(() => import('./pages/courier/CourierScanPage'));
const CourierProfilePage = lazy(() => import('./pages/courier/CourierProfilePage'));

function LegacyTrackRedirect() {
  const { code = '' } = useParams();
  return <Navigate to={`/track/${code.toUpperCase()}`} replace />;
}

export function App() {
  return (
    <Suspense fallback={<PageLoader />}>
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/registro" element={<RegisterPage />} />
        <Route path="/rastreo" element={<TrackingPage />} />
        <Route path="/track/:code" element={<TrackingPage />} />
        <Route path="/rastreo/:code" element={<LegacyTrackRedirect />} />

        <Route
          path="/app"
          element={
            <RequireRole role="ADMIN">
              <ConsoleLayout />
            </RequireRole>
          }
        >
          <Route index element={<DashboardPage />} />
          <Route path="pedidos" element={<OrdersPage />} />
          <Route path="pedidos/:orderId" element={<OrderDetailPage />} />
          <Route path="repartidores" element={<CouriersPage />} />
          <Route path="configuracion" element={<SettingsPage />} />
        </Route>

        <Route
          path="/repartidor"
          element={
            <RequireRole role="COURIER">
              <CourierLayout />
            </RequireRole>
          }
        >
          <Route index element={<CourierHomePage />} />
          <Route path="escanear" element={<CourierScanPage />} />
          <Route path="pedido/:orderId" element={<CourierOrderPage />} />
          <Route path="perfil" element={<CourierProfilePage />} />
        </Route>

        <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </Suspense>
  );
}
