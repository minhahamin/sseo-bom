import 'pretendard/dist/web/variable/pretendardvariable-dynamic-subset.css'
import { StrictMode, useCallback, useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Link, NavLink, Navigate, Route, Routes, useNavigate } from 'react-router-dom'
import { api, token, type Me } from './api'
import Admin from './pages/Admin'
import Advertiser from './pages/Advertiser'
import Blogger from './pages/Blogger'
import Browse from './pages/Browse'
import Guide from './pages/Guide'
import Login from './pages/Login'
import { PayFail, PaySuccess } from './pages/PayResult'
import MyPage from './pages/MyPage'
import NewCampaign from './pages/NewCampaign'
import Points from './pages/Points'
import './styles.css'
import { Icon, IconButton, ToastProvider, won } from './ui'

const MENU = {
  blogger: [['/my', '내 체험'], ['/points', '포인트·패널티']],
  advertiser: [['/campaigns', '내 캠페인'], ['/campaigns/new', '캠페인 등록'], ['/points', '포인트·패널티']],
  admin: [['/admin', '운영 관리']],
}

function App() {
  const [me, setMe] = useState<Me | null>(null)
  const [ready, setReady] = useState(!token.get())
  const navigate = useNavigate()
  const refresh = useCallback(async () => {
    if (token.get()) await api<Me>('/me').then(setMe, () => setMe(null))
    setReady(true)
  }, [])
  useEffect(() => { refresh() }, [refresh])
  const signIn = (t: string, user: Me) => {
    token.set(t)
    setMe(user)
    navigate(user.role === 'admin' ? '/admin' : user.role === 'advertiser' ? '/campaigns' : '/')
  }
  const signOut = () => { token.set(null); setMe(null); navigate('/') }
  if (!ready) return null

  return (
    <>
      <header className="top">
        <div>
          <Link to="/" className="logo"><i><Icon name="check" /></i>써봄</Link>
          <nav>
            <NavLink to="/" end>체험단 찾기</NavLink>
            <NavLink to="/guide">이용가이드</NavLink>
            {me && MENU[me.role].map(([to, label]) => <NavLink key={to} to={to} end>{label}</NavLink>)}
          </nav>
          {me ? (
            <div className="account">
              {me.role !== 'admin' && <Link to="/points" className="points">{won(me.points)}</Link>}
              <NavLink to="/mypage" className="name" title="마이페이지"><Icon name="user" />{me.name}</NavLink>
              <IconButton icon="logout" label="로그아웃" onClick={signOut} />
            </div>
          ) : <Link to="/login" className="btn"><Icon name="user" />로그인</Link>}
        </div>
      </header>
      <main>
        <Routes>
          <Route path="/" element={<Browse me={me} refresh={refresh} />} />
          <Route path="/guide" element={<Guide role={me?.role} />} />
          <Route path="/login" element={<Login signIn={signIn} />} />
          {me && <Route path="/mypage" element={<MyPage me={me} />} />}
          {me?.role === 'blogger' && <Route path="/my" element={<Blogger refresh={refresh} />} />}
          {me?.role === 'advertiser' && <>
            <Route path="/points/success" element={<PaySuccess refresh={refresh} />} />
            <Route path="/points/fail" element={<PayFail />} />
            <Route path="/campaigns" element={<Advertiser me={me} refresh={refresh} />} />
            <Route path="/campaigns/new" element={<NewCampaign me={me} refresh={refresh} />} />
          </>}
          {me && me.role !== 'admin' && <Route path="/points" element={<Points me={me} refresh={refresh} />} />}
          {me?.role === 'admin' && <Route path="/admin" element={<Admin />} />}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </>
  )
}

createRoot(document.getElementById('root')!).render(
  <StrictMode><BrowserRouter><ToastProvider><App /></ToastProvider></BrowserRouter></StrictMode>,
)
