import { useState, type FormEvent } from 'react'
import { api, type Me } from '../api'
import { IconButton, useAction } from '../ui'

export default function Login({ signIn }: { signIn: (token: string, user: Me) => void }) {
  const [join, setJoin] = useState(false)
  const { busy, run } = useAction()
  const send = (path: string, body: unknown) =>
    run(async () => { const res = await api<{ token: string; user: Me }>(path, body); signIn(res.token, res.user) })
  const submit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault()
    send(join ? '/signup' : '/login', Object.fromEntries(new FormData(e.currentTarget)))
  }
  return (
    <section className="card narrow">
      <div className="row">
        <h2>{join ? '회원가입' : '로그인'}</h2>
        {join && <IconButton icon="back" label="로그인으로 돌아가기" onClick={() => setJoin(false)} />}
      </div>
      <form onSubmit={submit}>
        {join && <>
          <label>가입 유형<select name="role"><option value="blogger">블로거</option><option value="advertiser">광고주</option></select></label>
          <label>이름<input name="name" required maxLength={50} /></label>
          <label>블로그 주소 (블로거)<input name="blog_url" type="url" placeholder="https://" /></label>
        </>}
        <label>아이디<input name="username" required minLength={4} autoComplete="username" /></label>
        <label>비밀번호 (8자 이상)<input name="password" type="password" required minLength={8} autoComplete={join ? 'new-password' : 'current-password'} /></label>
        <button className="btn" disabled={busy}>{join ? '가입하기' : '로그인'}</button>
      </form>
      {!join && <>
        <button type="button" className="btn ghost" onClick={() => setJoin(true)}>회원가입</button>
        <p className="sub">데모 계정으로 둘러보기</p>
        <div className="chips">
          {[['blogger3', '블로거'], ['advertiser', '광고주'], ...(import.meta.env.DEV ? [['admin', '관리자']] : [])].map(([id, label]) => (
            <button type="button" key={id} className="chip" disabled={busy}
              onClick={() => send('/login', { username: id, password: 'demo1234!' })}>{label}</button>
          ))}
        </div>
      </>}
    </section>
  )
}
