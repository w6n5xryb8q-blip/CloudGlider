import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { useAppStore } from './store/useAppStore';
import { ImportScreen }          from './screens/ImportScreen';
import { GLMappingScreen }       from './screens/GLMappingScreen';
import { TaxDashboardScreen }    from './screens/TaxDashboardScreen';
import { RecommendationsScreen } from './screens/RecommendationsScreen';
import { ExportScreen }          from './screens/ExportScreen';

export default function App() {
  const { state, patch } = useAppStore();

  return (
    <BrowserRouter>
      <Routes>
        <Route path="/"               element={<ImportScreen          state={state} patch={patch} />} />
        <Route path="/gl-mapping"     element={<GLMappingScreen       state={state} patch={patch} />} />
        <Route path="/tax-dashboard"  element={<TaxDashboardScreen    state={state} patch={patch} />} />
        <Route path="/recommendations"element={<RecommendationsScreen state={state} />} />
        <Route path="/export"         element={<ExportScreen          state={state} />} />
        <Route path="*"               element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}
