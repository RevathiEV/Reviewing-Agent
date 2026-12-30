import { lazy, Suspense } from 'react'
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom'
import Layout from './components/Layout'

const Dashboard = lazy(() => import('./pages/Dashboard'))
const Review = lazy(() => import('./pages/Review'))
const Tests = lazy(() => import('./pages/Tests'))
const Predictions = lazy(() => import('./pages/Predictions'))
const Actions = lazy(() => import('./pages/Actions'))
const Issues = lazy(() => import('./pages/Issues'))
const Repositories = lazy(() => import('./pages/Repositories'))
const RepositoryDetails = lazy(() => import('./pages/RepositoryDetails'))

function App() {
  return (
    <Router>
      <Layout>
        <Suspense fallback={<div className="py-12 text-center text-slate-400">Loading page…</div>}>
          <Routes>
            <Route path="/" element={<Repositories />} />
            <Route path="/dashboard" element={<Dashboard />} />
            <Route path="/review" element={<Review />} />
            <Route path="/tests" element={<Tests />} />
            <Route path="/predictions" element={<Predictions />} />
            <Route path="/actions" element={<Actions />} />
            <Route path="/issues" element={<Issues />} />
            <Route path="/repositories/:id" element={<RepositoryDetails />} />
          </Routes>
        </Suspense>
      </Layout>
    </Router>
  )
}

export default App

