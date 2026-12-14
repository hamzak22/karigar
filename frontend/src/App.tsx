import { BrowserRouter, Navigate, Route, Routes } from 'react-router'
import { AuthProvider } from './auth/AuthContext'
import { GuestOnly, RequireAuth } from './auth/guards'
import { AppShell, RequireWorker, SideHome } from './components/AppShell'
import { ToastProvider } from './components/Toast'
import Account from './pages/Account'
import BookingDetail from './pages/BookingDetail'
import Bookings from './pages/Bookings'
import Feed from './pages/Feed'
import FindWorkers from './pages/FindWorkers'
import Help from './pages/Help'
import JobDetail from './pages/JobDetail'
import Login from './pages/Login'
import MyBids from './pages/MyBids'
import MyJobs from './pages/MyJobs'
import Notifications from './pages/Notifications'
import PostJob from './pages/PostJob'
import Profile from './pages/Profile'
import Register from './pages/Register'
import Saved from './pages/Saved'
import SupportNew from './pages/SupportNew'
import SupportTicket from './pages/SupportTicket'
import WorkerPublic from './pages/WorkerPublic'

export default function App() {
  return (
    <AuthProvider>
      <ToastProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<GuestOnly><Login /></GuestOnly>} />
            <Route path="/register" element={<GuestOnly><Register /></GuestOnly>} />

            <Route element={<RequireAuth><AppShell /></RequireAuth>}>
              <Route index element={<SideHome />} />
              {/* Hiring: any account */}
              <Route path="jobs" element={<MyJobs />} />
              <Route path="jobs/new" element={<PostJob />} />
              <Route path="jobs/:id" element={<JobDetail />} />
              <Route path="workers" element={<FindWorkers />} />
              <Route path="workers/:id" element={<WorkerPublic />} />
              {/* Both sides */}
              <Route path="bookings" element={<Bookings />} />
              <Route path="bookings/:id" element={<BookingDetail />} />
              <Route path="notifications" element={<Notifications />} />
              <Route path="account" element={<Account />} />
              <Route path="help" element={<Help />} />
              <Route path="help/new" element={<SupportNew />} />
              <Route path="help/requests/:id" element={<SupportTicket />} />
              {/* Working: worker mode */}
              <Route path="feed" element={<RequireWorker><Feed /></RequireWorker>} />
              <Route path="bids" element={<RequireWorker><MyBids /></RequireWorker>} />
              <Route path="saved" element={<RequireWorker><Saved /></RequireWorker>} />
              <Route path="profile" element={<RequireWorker><Profile /></RequireWorker>} />
            </Route>

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </ToastProvider>
    </AuthProvider>
  )
}
