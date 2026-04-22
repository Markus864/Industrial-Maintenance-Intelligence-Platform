import { Routes, Route, Navigate } from 'react-router-dom';
import Layout from './components/Layout';
import ProtectedRoute from './components/ProtectedRoute';
import LoginPage from './pages/LoginPage';
import AssetsPage from './pages/AssetsPage';
import AssetDetailPage from './pages/AssetDetailPage';
import WorkOrderDetailPage from './pages/WorkOrderDetailPage';
import QRScanPage from './pages/QRScanPage';
import ReportsPage from './pages/ReportsPage';

export default function App() {
  return (
    <Routes>
      {/* Public routes */}
      <Route path="/login" element={<LoginPage />} />

      {/* Protected routes wrapped in Layout */}
      <Route element={<ProtectedRoute />}>
        <Route element={<Layout />}>
          <Route path="/assets" element={<AssetsPage />} />
          <Route path="/reports" element={<ReportsPage />} />
          <Route path="/assets/:assetId" element={<AssetDetailPage />} />
          <Route
            path="/assets/:assetId/work-orders/:woId"
            element={<WorkOrderDetailPage />}
          />
          <Route path="/qr-scan" element={<QRScanPage />} />
        </Route>
      </Route>

      {/* Root redirect */}
      <Route path="/" element={<Navigate to="/assets" replace />} />

      {/* Catch-all */}
      <Route path="*" element={<Navigate to="/assets" replace />} />
    </Routes>
  );
}
