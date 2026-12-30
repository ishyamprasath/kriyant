"use client";

import { createContext, FormEvent, ReactNode, useContext, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight, CircleUserRound, LogOut, X } from "lucide-react";
import { bindAccountSubject } from "@/lib/v1Api";
import { apiRequest } from "@/lib/api";
import { clearPreviewStorage } from "@/lib/spatial/preview";

export const localOpen = false;
type User = { preview?:boolean; subject?:string; site?:string; line?:string; email:string; name:string; role:"operator" | "supervisor" | "technician" | "local" };
const Session = createContext<User | null>(null);
export function useAccount() {
  const user = useContext(Session);
  if (!user) throw new Error("Missing session");
  return user;
}

function submit<T>(action:string, fields:FormData) {
  return apiRequest<T>("/api/auth/"+action, {
    method:"POST", body:JSON.stringify(Object.fromEntries(fields)),
  });
}

export function SessionGate({children}:{children:ReactNode}) {
  return <AuthenticatedSession>{children}</AuthenticatedSession>;
}

function AuthenticatedSession({children}:{children:ReactNode}) {
  const router=useRouter();
  const [canRegister,setCanRegister]=useState(false);
  const [canDemo,setCanDemo]=useState(false);
  const [register,setRegister]=useState(false);
  const [user,setUser]=useState<User|null>(null);
  const [loading,setLoading]=useState(true);
  const [error,setError]=useState("");

  const [emailVerification,setEmailVerification]=useState(false);
  const [invite,setInvite]=useState("");
  const [guest,setGuest]=useState("");
  const [codeSent,setCodeSent]=useState(false);
  const [pending,setPending]=useState(false);
  useEffect(()=>{
    let mounted=true;
    const expire=()=>{
      clearSpatialPreview();
      setUser(null);setRegister(false);setError("Session ended. Sign in again.");
    };
    window.addEventListener("session-ended",expire);
    apiRequest<{registration:boolean; email_verification:boolean}>("/api/auth/options")
      .then(o=>{if(mounted){setCanRegister(o.registration);setEmailVerification(o.email_verification)}}).catch(()=>{});
    apiRequest<{public_demo:boolean}>("/api/health")
      .then(h=>{if(mounted)setCanDemo(h.public_demo)}).catch(()=>{});
    apiRequest<User>("/api/auth/me").then(u=>{if(mounted){bindAccountSubject(u.subject);setUser(u)}})
      .catch(e=>{if(mounted && e.message!=="Sign in to continue.")setError("Unable to connect to the API.")})
      .finally(()=>{if(mounted)setLoading(false)});
    return ()=>{mounted=false; window.removeEventListener("session-ended",expire)};
  },[]);

  async function login(event:FormEvent<HTMLFormElement>){
    event.preventDefault();
    setPending(true);
    setError("");
    try {
      if(register && emailVerification && !codeSent){
        const fields=new FormData(event.currentTarget);
        await apiRequest("/api/auth/signup-code", {
          method:"POST", body:JSON.stringify({email:fields.get("email")}),
        });
        setCodeSent(true);
        return;
      }
      const signed=await submit<User>(register?"register":"login",new FormData(event.currentTarget));
      window.localStorage.removeItem("kriyant-active-org-id");
      bindAccountSubject(signed.subject);
      setUser(signed);
    }
    catch(e){setError(e instanceof Error ? e.message : "Sign-in failed.")}
    finally {setPending(false)}
  }

  async function openDemo(){
    setPending(true); setError("");
    try {
      const signed=await apiRequest<User>("/api/auth/demo", {
        method:"POST", body:JSON.stringify({name:guest.trim(),invite:invite.trim()}),
      });
      window.localStorage.removeItem("kriyant-active-org-id");
      bindAccountSubject(signed.subject); setUser(signed);
      router.replace(guest.trim()?"/?view=connect":"/machine-twin");
    } catch(e){setError(e instanceof Error ? e.message : "Demo sign-in failed.")}
    finally {setPending(false)}
  }

  if(loading)return <div className="session-loading">Opening Kriyant…</div>;
  if(user)return <Session.Provider value={user}>{children}</Session.Provider>;
  return <main className="kr-login kr">
    <form onSubmit={login}>
      <div className="kr-brand"><svg viewBox="0 0 32 32" width="28" height="28" fill="currentColor" aria-hidden="true">
        <path d="M3 3h6v26H3zM11 15 21 3h8L18 16l11 13h-8L11 17z"/>
      </svg>Kriyant</div>
      <h1>{register?"Create your account":"Sign in"}</h1>
      <p>{register?"Create one account for your workspaces.":"Sign in to open your workspaces."}</p>
      {register&&<label>Full name<input name="name" required maxLength={80} autoComplete="name"/></label>}
      <label>Email<input name="email" readOnly={register&&codeSent} type="email" required autoComplete="username"/></label>
      <label>Password<input key={String(register)} name="password" required type="password" minLength={register?12:1}
        maxLength={256} autoComplete={register?"new-password":"current-password"}/></label>
      {register&&<p>Use at least 12 characters.</p>}
      {register&&emailVerification&&codeSent&&<label>Verification code
        <input name="code" required autoComplete="one-time-code" maxLength={100}/>
        Check your email for the code. It expires in 15 minutes.
      </label>}
      {register&&codeSent&&<button type="button" disabled={pending} onClick={()=>{setCodeSent(false);setError("")}}>Change email or request another code</button>}
      {error&&<p role="alert">{error}</p>}
      <button type="submit" disabled={pending} className="solid">{pending?"Please wait…":register?(emailVerification&&!codeSent?"Send verification code":"Create account"):"Sign in"} <ArrowRight size={16}/></button>
      {canRegister&&<button className="kr-switch" type="button" disabled={pending} onClick={()=>{setError("");setCodeSent(false);setRegister(!register);}}>
        {register?"Back to sign in":"Create an account"}
      </button>}
      {!register&&canDemo&&<div className="kr-guest">
        <button type="button" disabled={pending} onClick={openDemo}>
          {invite.trim()?"Join demo":"Try demo"} <ArrowRight size={16}/>
        </button>
        <p>One-hour sandbox. Up to 3 users per organisation and 3 assistant requests per user daily.</p>
        <details><summary>Add a name or join a team</summary>
          <label>Display name<input value={guest} maxLength={60} onChange={e=>setGuest(e.target.value)}/></label>
          <label>Demo invite code<input autoComplete="off" value={invite} maxLength={32} onChange={e=>setInvite(e.target.value)}/></label>
        </details>
      </div>}
    </form>
  </main>;
}

function clearSpatialPreview() {
  try {
    clearPreviewStorage(window.sessionStorage);
  } catch {
    // A failed clear stays classic on the next read when storage throws.
  }
}

export function AccountMenu(){
  return <SignedInMenu/>;
}
export function DemoUsage({details=false}:{details?:boolean}){
  const {preview}=useAccount();
  const [usage,setUsage]=useState<{remaining:number;seats:number;invite:string;org_used:number}>();
  useEffect(()=>{
    if(!preview)return;
    let active=true;
    const refresh=()=>apiRequest<NonNullable<typeof usage>>("/api/auth/demo-usage")
      .then(data=>{if(active)setUsage(data)}).catch(()=>{if(active)setUsage(undefined)});
    void refresh();
    window.addEventListener("demo-usage",refresh);
    return ()=>{active=false;window.removeEventListener("demo-usage",refresh)};
  },[preview]);
  if(!preview||!usage)return null;
  return <div>
    <small>{usage.remaining} of 3 assistant requests left. Resets at midnight UTC.</small>
    {details&&<>
      <p>{usage.seats}/3 users · {usage.org_used}/9 requests today</p>
      <label>Invite another demo user<input readOnly value={usage.invite} onFocus={e=>e.target.select()}/></label>
      <small>Share this code only with teammates. They can edit your sandbox.</small>
    </>}
  </div>;
}

function SignedInMenu(){
  const user=useAccount();
  const modal=useRef<HTMLDialogElement>(null);
  const [message,setMessage]=useState("");
  async function change(event:FormEvent<HTMLFormElement>){
    event.preventDefault();
    const form=event.currentTarget;
    try {
      await submit("password",new FormData(form));
      form.reset();
      setMessage("Password changed. Other sessions have been signed out.");
    } catch(e){setMessage(e instanceof Error ? e.message : "Password change failed.")}
  }
  async function logout(){
    try {
      await submit("logout",new FormData());
      clearSpatialPreview();
      window.localStorage.removeItem("kriyant-active-org-id");
      window.location.replace("/");
    } catch {setMessage("Unable to sign out. Check the connection.")}
  }
  return <>
    <button className="account" aria-label="My account" onClick={()=>{window.dispatchEvent(new Event("demo-usage"));modal.current?.showModal()}}>
      <CircleUserRound/><span>{user.name}</span>
    </button>
    <dialog ref={modal} onClose={()=>{setMessage("");modal.current?.querySelector("form")?.reset()}}>
      <div className="inline record-head"><h2>{user.name} · {user.role}</h2>
        <button aria-label="Close account" onClick={()=>modal.current?.close()}><X/></button>
      </div>
      <p className="muted">{user.email}</p>
      {user.preview ? <DemoUsage details/> : <form className="stack" onSubmit={change}>
        <label>Current password<input name="current" type="password" autoComplete="current-password" required/></label>
        <label>New password (12 characters minimum)<input name="replacement" type="password" autoComplete="new-password" minLength={12} maxLength={256} required/></label>
        <button className="button primary">Change password</button>
      </form>}
      {message && <p role="status">{message}</p>}
      <button className="button" onClick={logout}><LogOut/>Sign out</button>
    </dialog>
  </>;
}
