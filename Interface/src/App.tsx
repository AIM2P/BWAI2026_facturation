import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import Layout from '@/components/Layout';
import Dashboard from '@/pages/Dashboard';
import Documents from '@/pages/Documents';
import ExtractionReview from '@/pages/ExtractionReview';
import Factures from '@/pages/Factures';
import FactureDetail from '@/pages/FactureDetail';
import Partenaires from '@/pages/Partenaires';
import Produits from '@/pages/Produits';
import Anomalies from '@/pages/Anomalies';
import Audit from '@/pages/Audit';
import Parametres from '@/pages/Parametres';
import Relances from '@/pages/Relances';
import { api } from '@/services/api';

/** « Extraction intelligente » ouvre le dernier document à vérifier, sinon la liste des documents. */
function ExtractionIndex() {
  const doc = api.listDocuments().find((d) => d.statutExtraction === 'termine' && !d.invoiceId)
    ?? api.listDocuments().find((d) => d.statutExtraction === 'termine');
  return <Navigate to={doc ? `/extraction/${doc.id}` : '/documents'} replace />;
}

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<Layout />}>
          <Route path="/" element={<Dashboard />} />
          <Route path="/documents" element={<Documents />} />
          <Route path="/extraction" element={<ExtractionIndex />} />
          <Route path="/extraction/:documentId" element={<ExtractionReview />} />
          <Route path="/factures" element={<Factures />} />
          <Route path="/factures/:factureId" element={<FactureDetail />} />
          <Route path="/relances" element={<Relances />} />
          <Route path="/partenaires" element={<Partenaires />} />
          <Route path="/produits" element={<Produits />} />
          <Route path="/anomalies" element={<Anomalies />} />
          <Route path="/audit" element={<Audit />} />
          <Route path="/parametres" element={<Parametres />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
