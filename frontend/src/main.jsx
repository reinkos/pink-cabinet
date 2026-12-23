import React, {useState, useEffect} from 'react';
import {createRoot} from 'react-dom/client';
import './style.css';

const names = {public:'Открытый', internal:'Внутренний', confidential:'Конфиденциальный', secret:'Секретный'};
const descriptions = {
  public:'Общие сведения и правила нашего пространства.',
  internal:'Внутренние инструкции для участников клуба.',
  confidential:'Сведения об учётных записях ограниченного доступа.',
  secret:'Материалы специального назначения.'
};
const marks = {public:'♡',internal:'✿',confidential:'♢',secret:'✦'};

class ApiError extends Error {
  constructor(status, message) {super(status + ' — ' + message); this.status = status;}
}
async function api(path, {token, data, method} = {}) {
  const headers = {};
  if (token) headers.Authorization = 'Bearer ' + token;
  if (data !== undefined) headers['Content-Type'] = 'application/json';
  const response = await fetch('/api' + path, {
    method: method || (data !== undefined ? 'POST' : 'GET'),
    headers, body: data !== undefined ? JSON.stringify(data) : undefined,
    cache:'no-store'
  });
  const result = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = Array.isArray(result.detail)
      ? result.detail.map(x => x.message || 'Некорректное значение').join(' ')
      : result.detail || 'Ошибка соединения с сервером';
    throw new ApiError(response.status, detail);
  }
  return result;
}

function Avatar({user, large=false}) {
  return <span className={'avatar'+(large?' avatar-large':'')}>
    {user?.avatar ? <img src={user.avatar} alt="Аватар пользователя"/> : <span>{(user?.display_name || user?.login || '♡').slice(0,1).toUpperCase()}</span>}
  </span>;
}
function Level({level}) {return <span className={'level-badge '+level}>{level} · {names[level]}</span>;}
function Notice({notice}) {return notice && <div role="status" className={'notice '+(notice.ok?'good':'bad')}>{notice.text}</div>;}

function Home({user,go}) {
  return <main className="home">
    <section className="home-copy">
      <div className="eyebrow">Private members' club</div>
      <h1>Pink<br/><span>Cabinet</span><sup>✦</sup></h1>
      <p className="lead">Личное пространство для тех, кто ценит приватность и немного гламура.</p>
      <button className="primary home-cta" onClick={()=>go(user?'/information':'/register')}>{user?'Открыть библиотеку':'Вступить в клуб'} <span>♡</span></button>
      {!user && <button className="text-button home-login" onClick={()=>go('/login')}>Уже есть аккаунт? Войти</button>}
    </section>
    <section className="hero-art" aria-hidden="true">
      <div className="glow-ring"></div><div className="spark spark-a">✦</div><div className="spark spark-b">✧</div><div className="spark spark-c">✦</div>
      <div className="lux-folder"><div className="folder-tab"></div><div className="folder-face"><div className="folder-heart">♡</div><span>PRIVATE</span><small>pink cabinet</small></div></div>
    </section>
  </main>;
}

function Auth({path,go,onLogin,initialNotice}) {
  const register = path === '/register';
  const [form,setForm]=useState({login:'',password:''});
  const [notice,setNotice]=useState(initialNotice || null);
  const [busy,setBusy]=useState(false);
  async function submit(e) {
    e.preventDefault(); setBusy(true);setNotice(null);
    try {
      if (register) {
        const reply=await api('/register',{data:form});
        setNotice({ok:true,text:'201 — '+reply.message+'. Допуск: '+reply.clearance+'. Теперь можно войти.'});
        setForm(v=>({...v,password:''}));
      } else {
        const reply=await api('/login',{data:form});
        await onLogin(reply.access_token);
      }
    } catch(error) {setNotice({ok:false,text:error.message});}
    finally {setBusy(false);}
  }
  return <main className="auth-layout">
    <section className="intro">
      <p className="eyebrow">Pink Cabinet</p><h1>{register?'Вступай в клуб.':'С возвращением!'}</h1>
      <p className="lead">{register?'Создай аккаунт и получи доступ к своей личной библиотеке.':'Твоя библиотека и личный профиль ждут тебя.'}</p>
      <div className="auth-art" aria-hidden="true"><span>♡</span><i>✦</i></div>
    </section>
    <section className="panel auth-panel">
      <nav className="tabs" aria-label="Учётная запись">
        <button onClick={()=>go('/register')} className={register?'active':''}>Регистрация</button>
        <button onClick={()=>go('/login')} className={!register?'active':''}>Вход</button>
      </nav>
      <h2>{register?'Создать аккаунт':'Войти в аккаунт'}</h2>
      <form onSubmit={submit}>
        <label htmlFor="login">Логин</label>
        <input id="login" autoComplete="username" value={form.login} onChange={e=>setForm({...form,login:e.target.value})} required placeholder="pink_user"/>
        <label htmlFor="password">Пароль</label>
        <input id="password" type="password" autoComplete={register?'new-password':'current-password'} value={form.password} onChange={e=>setForm({...form,password:e.target.value})} required placeholder="Введите пароль"/>
        {register && <small>8–128 символов: A–Z, a–z, цифра и специальный символ.</small>}
        <button className="primary" disabled={busy}>{busy?'Обработка…':register?'Зарегистрироваться':'Войти'}</button>
      </form>
      <Notice notice={notice}/>
      {notice?.ok && register && <button className="text-button" onClick={()=>go('/login')}>Перейти ко входу →</button>}
    </section>
  </main>;
}

function Library({token,user,go}) {
  const [data,setData]=useState(null),[error,setError]=useState(null);
  useEffect(()=>{let active=true;api('/resources',{token}).then(v=>active&&setData(v)).catch(e=>active&&setError(e));return()=>{active=false;};},[token]);
  return <main className="dashboard">
    <div className="overview"><div><p className="eyebrow">Твоя библиотека</p><h1>Информация</h1><p className="muted">{user?'Материалы, доступные твоему аккаунту.':'Открытые материалы доступны без регистрации.'}</p></div>{user?<Level level={user.clearance}/>:<span className="level-badge public">Гость · public</span>}</div>
    {error && <Notice notice={{ok:false,text:error.message}}/>}
    {!data && !error && <p role="status">Загрузка…</p>}
    {data && <div className="material-grid">{data.map(resource=>
      <a href={'/information/'+resource.id} onClick={e=>{e.preventDefault();go('/information/'+resource.id);}} className={'material panel '+resource.classification} key={resource.id}>
        <div className="material-top"><span className="material-icon" aria-hidden="true">{marks[resource.classification]}</span><span className="level-badge">{resource.classification}</span></div>
        <h2>{resource.title}</h2><p className="muted">{descriptions[resource.classification]}</p><span className="material-link">Читать материал →</span>
      </a>)}</div>}
  </main>;
}

function Material({id,token,go}) {
  const [doc,setDoc]=useState(null),[error,setError]=useState(null);
  useEffect(()=>{let active=true;api('/resources/'+encodeURIComponent(id),{token}).then(v=>active&&setDoc(v)).catch(e=>active&&setError(e));return()=>{active=false;};},[id,token]);
  return <main className="dashboard">
    <button className="text-button back" onClick={()=>go('/information')}>← В библиотеку</button>
    {error ? <section className="panel error-page"><div className="error-number">{error.status || '!'}</div><h1>{error.status===403?'Доступ закрыт':'Документ недоступен'}</h1><p>{error.message}</p><button className="primary" onClick={()=>go('/information')}>К доступным материалам</button></section> :
      !doc ? <p role="status">Загрузка…</p> :
      <article className={'panel dossier '+doc.classification}>
        <div className="dossier-top"><Level level={doc.classification}/><span className="material-icon">{marks[doc.classification]}</span></div>
        {doc.classification==='secret' && <div className="stamp">СОВЕРШЕННО СЕКРЕТНО</div>}
        <h1>{doc.title}</h1>
        {doc.classification==='secret' && <div className="dossier-code">PX-007 / Оперативный архив</div>}
        <p className="document-content">{doc.content}</p>
        {doc.registry && <section className="registry"><h2>Реестр участников</h2><p className="muted">Пароли и их хэши недоступны для просмотра.</p>
          <div className="table-wrap"><table><thead><tr><th>Логин</th><th>Ник</th><th>Допуск</th><th>Пароль</th></tr></thead><tbody>
            {doc.registry.map(row=><tr key={row.login}><td>{row.login}</td><td>{row.display_name}</td><td><span className={'level-badge '+row.clearance}>{row.clearance}</span></td><td><span className="good-text">{row.password_status}</span></td></tr>)}
          </tbody></table></div>
        </section>}
      </article>}
  </main>;
}

function Profile({user,token,setUser,onPasswordChanged}) {
  const [name,setName]=useState(user.display_name),[photo,setPhoto]=useState(user.avatar),[notice,setNotice]=useState(null),[busy,setBusy]=useState(false);
  const [passwords,setPasswords]=useState({old_password:'',new_password:'',confirm:''}),[pwNotice,setPwNotice]=useState(null),[pwBusy,setPwBusy]=useState(false),[fileBusy,setFileBusy]=useState(false);
  async function pickPhoto(e) {
    const file=e.target.files?.[0];e.target.value='';
    if(!file)return;
    if(!['image/png','image/jpeg','image/webp'].includes(file.type) || file.size>2*1024*1024) {setNotice({ok:false,text:'Выбери PNG, JPEG или WebP до 2 МБ.'});return;}
    setFileBusy(true);setNotice(null);
    try {const result=await new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result);reader.onerror=reject;reader.readAsDataURL(file);});setPhoto(result);}
    catch {setNotice({ok:false,text:'Не удалось открыть файл.'});}
    finally {setFileBusy(false);}
  }
  async function save(e) {
    e.preventDefault();setBusy(true);setNotice(null);
    try{const updated=await api('/me',{token,method:'PATCH',data:{display_name:name,avatar:photo}});setUser(updated);setName(updated.display_name);setPhoto(updated.avatar);setNotice({ok:true,text:'Профиль сохранён.'});}
    catch(error){setNotice({ok:false,text:error.message});}
    finally{setBusy(false);}
  }
  async function change(e) {
    e.preventDefault();setPwNotice(null);
    if(passwords.new_password!==passwords.confirm){setPwNotice({ok:false,text:'Новые пароли не совпадают.'});return;}
    setPwBusy(true);
    try{const result=await api('/me/password',{token,data:{old_password:passwords.old_password,new_password:passwords.new_password}});onPasswordChanged(result.message);}
    catch(error){setPwNotice({ok:false,text:error.message});}
    finally{setPwBusy(false);}
  }
  return <main className="dashboard">
    <div className="overview"><div><p className="eyebrow">Личное пространство</p><h1>Мой профиль</h1></div><Level level={user.clearance}/></div>
    <div className="profile-layout">
      <section className="panel profile-settings">
        <h2>Твой образ</h2>
        <div className="avatar-editor"><Avatar user={{...user,avatar:photo,display_name:name}} large/>
          <div><label className="secondary file-button">Выбрать фото<input type="file" accept="image/png,image/jpeg,image/webp" onChange={pickPhoto}/></label><button className="text-button remove-photo" onClick={()=>setPhoto(null)} disabled={fileBusy}>Удалить фото</button><small>PNG, JPEG, WebP · до 2 МБ</small></div>
        </div>
        <form onSubmit={save}>
          <label htmlFor="nickname">Никнейм</label><input id="nickname" value={name} maxLength={48} required onChange={e=>setName(e.target.value)}/>
          <label htmlFor="fixed-login">Логин (не изменяется)</label><input id="fixed-login" value={user.login} readOnly/>
          <button className="primary" disabled={busy||fileBusy}>{busy?'Сохранение…':'Сохранить профиль'}</button>
        </form>
        <Notice notice={notice}/>
      </section>
      <section className="panel profile-settings">
        <h2>Смена пароля</h2><p className="muted">Для изменения необходимо подтвердить старый пароль.</p>
        <form onSubmit={change}>
          {[['old_password','Текущий пароль'],['new_password','Новый пароль'],['confirm','Повтори новый пароль']].map(([field,label])=><React.Fragment key={field}><label htmlFor={field}>{label}</label><input id={field} type="password" autoComplete={field==='old_password'?'current-password':'new-password'} required value={passwords[field]} onChange={e=>setPasswords(v=>({...v,[field]:e.target.value}))}/></React.Fragment>)}
          <small>8–128 символов, заглавная и строчная буквы латиницы, цифра и специальный символ.</small>
          <button className="primary" disabled={pwBusy}>{pwBusy?'Обработка…':'Изменить пароль'}</button>
        </form><Notice notice={pwNotice}/>
      </section>
    </div>
  </main>;
}

function App() {
  const [path,setPath]=useState(location.pathname),[token,setToken]=useState(()=>sessionStorage.getItem('pink_token')),[user,setUser]=useState(null),[loading,setLoading]=useState(()=>Boolean(sessionStorage.getItem('pink_token'))),[loginNotice,setLoginNotice]=useState(null);
  function go(next){history.pushState(null,'',next);setPath(next);if(next!=='/login')setLoginNotice(null);}
  useEffect(()=>{const listener=()=>setPath(location.pathname);window.addEventListener('popstate',listener);return()=>window.removeEventListener('popstate',listener);},[]);
  useEffect(()=>{
    if(!token)return;
    let active=true;
    api('/me',{token}).then(v=>{if(active)setUser(v);}).catch(()=>{if(active){sessionStorage.removeItem('pink_token');setToken(null);setUser(null);}}).finally(()=>{if(active)setLoading(false);});
    return()=>{active=false;};
  },[token]);
  async function onLogin(nextToken) {
    const account=await api('/me',{token:nextToken});
    sessionStorage.setItem('pink_token',nextToken);setToken(nextToken);setUser(account);setLoading(false);go('/information');
  }
  function logout(){sessionStorage.removeItem('pink_token');setToken(null);setUser(null);setLoading(false);go('/');}
  function passwordChanged(message){logout();setLoginNotice({ok:true,text:message});go('/login');}
  const protectedPage=path==='/profile';
  const docId=path.match(/^\/information\/(\d+)$/)?.[1];
  let page;
  if(loading) page=<main className="dashboard"><p role="status">Загрузка…</p></main>;
  else if(protectedPage&&!user)page=<main className="dashboard"><section className="panel error-page"><div className="error-number">401</div><h1>Только для участников</h1><p>Войди в аккаунт, чтобы открыть этот раздел.</p><button className="primary" onClick={()=>go('/login')}>Войти</button></section></main>;
  else if(path==='/')page=<Home user={user} go={go}/>;
  else if(path==='/register'||path==='/login')page=user?<Home user={user} go={go}/>:<Auth key={path} path={path} go={go} onLogin={onLogin} initialNotice={loginNotice}/>;
  else if(path==='/information')page=<Library key={path} token={token} user={user} go={go}/>;
  else if(docId)page=<Material key={path} id={docId} token={token} go={go}/>;
  else if(path==='/profile')page=<Profile key={path} user={user} token={token} setUser={setUser} onPasswordChanged={passwordChanged}/>;
  else page=<main className="dashboard"><section className="panel error-page"><div className="error-number">404</div><h1>Страница не найдена</h1><button className="primary" onClick={()=>go('/')}>На главную</button></section></main>;
  return <div className="shell">
    <header className="header">
      <a className="brand" href="/" onClick={e=>{e.preventDefault();go('/');}}><span className="mark">♡</span><span>Pink<span className="brand-light"> Cabinet</span></span></a>
      <nav className="main-nav"><a className={path==='/'?'current':''} href="/" onClick={e=>{e.preventDefault();go('/');}}>Главная</a><a className={path.startsWith('/information')?'current':''} href="/information" onClick={e=>{e.preventDefault();go('/information');}}>Информация</a></nav>
      {user ? <div className="account-nav"><a className="account-link" href="/profile" onClick={e=>{e.preventDefault();go('/profile');}}><Avatar user={user}/><span>{user.display_name}</span></a><button className="logout" onClick={logout}>Выйти</button></div> : <button className="secondary header-login" onClick={()=>go('/login')}>Войти</button>}
    </header>
    {page}
    <footer>Pink Cabinet <span>♡</span> 2026</footer>
  </div>;
}
createRoot(document.getElementById('root')).render(<App/>);
