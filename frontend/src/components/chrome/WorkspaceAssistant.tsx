"use client";

import {DemoUsage,useAccount} from "../Session";
import VoiceOrb from "../spatial/VoiceOrb";
import {useAssistantVoice} from "./useAssistantVoice";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {TwinVoiceContext} from "./TwinVoice";
import { useContext, useEffect, useRef, useId, useState } from "react";
import { ArrowUp, Sparkles, X, History, Mic, Square, RotateCcw } from "lucide-react";
import { enterpriseFetch } from "@/lib/enterpriseApi";
import { fetchExperience, fetchIncidents, fetchMachines, fetchProcessTwin } from "@/lib/twinApi";
import { useEnterprise } from "./EnterpriseProvider";
import {PhonePair} from "./PhonePair";
import {onboard, pause, type Confirm} from "./visibleActions";
import {routes, parseCommands, validate, perform, label, type Step} from "./workflow";
import {requestedSetup,setupDetails,setupValue} from "./setupMemory";
import styles from "./WorkspaceAssistant.module.css";

type Plan = {
  steps?: Step[];
  action: "workflow" | "navigate" | "inspect" | "draft_lesson" | "reply";
  target: keyof typeof routes;
  reply: string;
  title: string;
  content: string;
};
type Entry = { phone?:boolean; message: string; reply: string; rows?: string[]; href?: string };

async function inspect(target: Plan["target"]): Promise<string[]> {
  switch (target) {
    case "machine": {
      const data = await fetchMachines();
      if (data.error) throw new Error(data.error);
      return data.machines.slice(0, 8).map(machine => `${machine.name} · ${machine.status}`);
    }
    case "process": {
      const data = await fetchProcessTwin();
      if (data.error) throw new Error(data.error);
      return [
        ...data.shifts.slice(0, 4).map(shift => `${shift.name} · ${shift.window}`),
        ...data.orders.slice(0, 4).map(order => `${order.id} · ${order.status}`),
      ];
    }
    case "experience": {
      const data = await fetchExperience();
      if (data.error) throw new Error(data.error);
      return data.records.slice(0, 8).map(record => `${record.title} · ${record.status.replaceAll("_", " ")}`);
    }
    case "incidents": {
      const data = await fetchIncidents();
      if (data.error) throw new Error(data.error);
      return data.incidents.slice(0, 8).map(incident => `${incident.title} · ${incident.status}`);
    }
    default:
      throw new Error("This view does not support inspection.");
  }
}

function narration(entry:Entry){
  return [entry.reply,...(entry.rows||[])].filter(Boolean).join("\n");
}

export function WorkspaceAssistant({ onClose,listenRequest=0 }: { onClose: () => void;listenRequest?:number }) {
  const twin=useContext(TwinVoiceContext);
  const { orgId, language, activeOrg,loadingSession,session,devRole } = useEnterprise();
  const router = useRouter();
  const heading = useId();
  const {preview}=useAccount();
  const [message, setMessage] = useState("");
  const scope=JSON.stringify([session?.user_id,orgId,session?.role,devRole]);
  const key="kriyant.assistant.v1."+scope;
  const voice=useAssistantVoice(scope,orgId,language);
  const [show,setShow]=useState(false);
  const [remember,setRemember]=useState(true);
  const [memory,setMemory]=useState<{key:string;entries:Entry[]}>({key:"",entries:[]});
  const history=memory.key===key?memory.entries:[];
  const latest=history.at(-1);
  const [storageError,setStorageError]=useState(false);
  useEffect(()=>{
    setShow(false);setRemember(true);setMessage("");setStorageError(false);
    let entries:Entry[]=[];
    try{
      const saved=session?.user_id?JSON.parse(localStorage.getItem(key)||"[]"):[];
      if(Array.isArray(saved))entries=saved.filter(e=>typeof e?.message==="string"&&typeof e.reply==="string"&&
        (!e.rows||(Array.isArray(e.rows)&&e.rows.every((v:unknown)=>typeof v==="string")))).slice(-40);
    }catch{setStorageError(true)}
    setMemory({key,entries});
  },[key,session?.user_id]);
  useEffect(()=>{
    if(memory.key!==key||!session?.user_id)return;
    try{
      if(memory.entries.length)localStorage.setItem(key,JSON.stringify(memory.entries));
      else localStorage.removeItem(key);
    }catch{setStorageError(true)}
  },[key,memory,session?.user_id]);
  const complete=useRef((entry:Entry)=>{});
  complete.current=entry=>{
    setMemory(old=>({key,entries:[...(old.key===key?old.entries:[]),entry].slice(-40)}));
    void voice.say(narration(entry));
  };
  const [draft, setDraft] = useState<{ title: string; content: string; language: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");


  const current=useRef({orgId,activeOrg,loadingSession});
  current.current={orgId,activeOrg,loadingSession};
  const expected=useRef(orgId);
  const cancel=useRef(new AbortController());
  const [queue,setQueue]=useState<Step[]>([]);
  const [index,setIndex]=useState(0);
  useEffect(()=>{
    if(orgId!==expected.current){
      cancel.current.abort();
      setDraft(null);setMode("changes");setQueue([]);
      approval?.(false);setApproval(null);
      expected.current=orgId;
    }
  },[orgId]);
  const [mode,setMode]=useState("changes");
  const [step,setStep]=useState("");
  const [approval,setApproval]=useState<((ok:boolean)=>void)|null>(null);
  const locked=useRef(false);
  const alive=useRef(true);
  const thread=useRef<HTMLDivElement>(null);
  useEffect(()=>{alive.current=true;return ()=>{alive.current=false;cancel.current.abort();};},[]);
  useEffect(()=>{if(thread.current)thread.current.scrollTop=thread.current.scrollHeight;},[history,show,step,error,draft,approval,index]);

  async function run(raw:string,send?:(text:string,href?:string)=>void){
    const text=raw.trim();
    if (!text || locked.current || busy || draft) {send?.("Finish the current task on desktop first.");return;}
    voice.stop();
    locked.current=true;
    const controller=cancel.current=new AbortController();
    const check=()=>{
      if(!alive.current||controller.signal.aborted||current.current.orgId!==expected.current)throw Error("Workflow stopped.");
    };
    setQueue([]);setIndex(0);
    setBusy(true);
    setError("");
    if(!send)setMessage("");
    const item:Entry={phone:!!send,message:(send?"Phone · ":"")+text,reply:""};

    const confirm:Confirm=Object.assign(async(label:string,change:boolean)=>{
      check();
      if(!alive.current)throw new Error("Session closed.");
      setStep(label);
      if(mode==="every" || (mode==="changes"&&change)){
        send?.("Waiting for desktop approval · "+label);
        const ok=await new Promise<boolean>(resolve=>setApproval(()=>resolve));
        setApproval(null);
        if(!ok)throw new Error("Cancelled on desktop.");
      }
      check();
    },{check});
    try {
      const desktop=remember&&!send?history.filter(e=>e.message&&!e.phone&&!e.message.startsWith("Phone · ")):[];
      const form=send?null:document.querySelector<HTMLFormElement>(".kr-setup form");
      const entered=(field:string)=>{
        const input=form?.querySelector<HTMLInputElement>('input[name="'+field+'"]');
        return input?.value===input?.dataset.assistantValue?undefined:input?.value.trim();
      };
      const names=setupDetails(desktop.map(e=>e.message),text,
        {org:entered("org"),site:entered("site"),line:entered("line")});
      const wantsSetup=!send&&requestedSetup(text);
      const direct=parseCommands(text);
      // Resolve the setup before any automation. Do not let a model supply defaults.
      const setup=wantsSetup?setupValue(names):null;
      if(!wantsSetup&&!direct&&!send&&remember&&/^(?:what|which).*\b(?:setup details|workspace details|company name|site name|production line name)\b/i.test(text)){
        item.reply=[names.org&&"Company "+names.org,names.site&&"Site "+names.site,names.line&&"Production line "+names.line].filter(Boolean).join(". ")||"I have no saved setup details yet.";
        return;
      }
      const setupOnly=setup&&!direct&&!/;|\b(then|also|generate|simulate|start|open|inject|forecast|navigate|run|check)\b/i.test(text);
      const explicit=direct||(setupOnly?[{action:"onboard",target:/\b(it infrastructure|IT:|cluster)\b/i.test(text)?"it":"manufacturing",value:setup!}]:undefined);
      if(!direct && /\bbrowser (click|fill|wait for)\b/i.test(text))throw Error("I can only control this Kriyant workspace.");
      const view=send?"":twin?.current()||"";
      const planRequest=()=>enterpriseFetch<Plan>("/v1/enterprise/assistant/plan",{
          orgId,method:"POST",signal:AbortSignal.any([AbortSignal.timeout(32000),controller.signal]),
          body:JSON.stringify({view,message:setup?"Onboard "+setup+". Other requested steps from this instruction: "+text:text,language,history:!setup?
            desktop.slice(-6)
              .map(e=>({question:e.message.slice(0,500),answer:narration(e).slice(0,1000)})):[]})
        }).finally(()=>{if(preview)window.dispatchEvent(new Event("demo-usage"))});
      const plan:Plan=explicit?{action:"workflow",steps:explicit,target:"home",reply:"",title:"",content:""}:
        await planRequest().catch(error=>{
          check();
          if(preview||!String(error).includes("could not prepare"))throw error;
          setStep("Retrying the plan before taking any actions…");
          return planRequest();
        });
      check();
      if(plan.action==="reply")item.reply=plan.reply;
      else if(plan.action==="draft_lesson"){
        if(!orgId)throw Error("Create a workspace first.");
        if(mode==="full"){
          await enterpriseFetch("/v1/enterprise/assistant/lessons",{orgId,method:"POST",body:JSON.stringify({title:plan.title,content:plan.content,language_code:language})});
          item.reply="Lesson saved for review.";item.href=routes.experience;
        }else{
          setDraft({title:plan.title,content:plan.content,language});
          item.reply="Review the draft on desktop.";
        }
      }else{
        const steps=plan.action==="workflow"?plan.steps??[]:[{action:plan.action,target:plan.target}];
        for(const task of steps){
          if(task.action==="onboard"){
            if(!setup)throw Error("Please explicitly request workspace creation and provide the three names.");
            task.value=setup;
          }
          if(task.action==="fill"&&/^(?:org|organi[sz]ation|company|site|line|production line|environment|cluster)$/i.test(task.target?.trim()||"")&&!direct)
            throw Error("Use the onboarding command to fill workspace details.");
        }
        if(setup&&steps[0]?.action!=="onboard")throw Error("Please confirm the workspace setup before requesting more steps.");
        validate(steps,!!send);
        if(!orgId&&steps[0].action!=="onboard")throw Error("Start by providing your company, site and production line.");
        setQueue(steps);
        const driftTimes=new Map<string,number>();
        const results:string[]=[];
        item.rows=results;
        for(const [i,task] of steps.entries()){
          check();
          setIndex(i);
          setStep(label(task));
          send?.((i+1)+"/"+steps.length+" · "+label(task));
          if(task.action==="onboard"){
            const names=task.value!.split("|").map(v=>v.trim());
            let saved="";
            await onboard(names,task.target==="it",confirm,router.push,id=>{
              if(controller.signal.aborted)return;
              expected.current=saved=id;
            });
            const end=Date.now()+20000;
            while(!controller.signal.aborted && Date.now()<end && (!saved||current.current.activeOrg?.id!==saved||current.current.loadingSession||location.search))await pause(180);
            check();
            if(!saved||current.current.activeOrg?.id!==saved||current.current.loadingSession)throw Error("Setup not confirmed. Check Home before retrying.");
            results.push("Onboarded "+names[0]);
          }else if(task.action==="inspect"){
            await confirm("Read "+task.target+" records",false);
            const rows=await inspect(task.target as Plan["target"]);
            results.push(...(rows.length?rows:["No records found."]));
          }else results.push(await perform(task,confirm,router.push,driftTimes));
          check();
          setIndex(i+1);
          item.href=task.action==="inspect"?routes[task.target as Plan["target"]]:location.pathname+location.search;
          await pause(250);
        }
        item.reply=steps.length===1?"Done.":"Completed "+steps.length+" steps.";
      }
      send?.([item.reply,...(item.rows??[])].join("\n").slice(0,8000),item.href);
    }catch(failure){

      if(!item.rows?.length)delete item.rows;
      item.reply=failure instanceof Error?failure.message:"Task failed.";
      send?.(item.reply);
    }finally{
      if(alive.current&&current.current.orgId===expected.current&&!controller.signal.aborted)complete.current(item);
      setQueue([]);
      setBusy(false);setStep("");locked.current=false;
    }
  }

  // Use the restored history even if the one-tap recorder started before hydration.
  const submitVoice=useRef(run);
  submitVoice.current=run;
  const started=useRef(0);
  useEffect(()=>{
    if(!listenRequest||memory.key!==key||started.current===listenRequest)return;
    const timer=setTimeout(()=>{
      started.current=listenRequest;
      if(!busy&&!draft&&!voice.stream&&!voice.waiting)void voice.listen(text=>void submitVoice.current(text));
    },0);
    return ()=>clearTimeout(timer);
  },[listenRequest,memory.key,key]);

  async function saveLesson() {
    if (!draft || busy) return;
    setBusy(true);
    setError("");
    try {
      await enterpriseFetch("/v1/enterprise/assistant/lessons", {
        orgId, method: "POST",
        body: JSON.stringify({ title: draft.title, content: draft.content, language_code: draft.language }),
      });
      complete.current({
        message: "", reply: "Lesson saved as pending review.", href: routes.experience,
      });
      setDraft(null);
      router.push(routes.experience);
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : "Could not save the lesson.");
    } finally {
      setBusy(false);
    }
  }

  return <aside className={styles.panel} aria-labelledby={heading}>
    <header className={styles.header}>
      <h2 id={heading}><Sparkles size={17}/> Workspace assistant</h2>
      <button type="button" onClick={()=>{approval?.(false);onClose();}} aria-label="Close assistant"><X size={19}/></button>
    </header>
    <div ref={thread} className={styles.thread} aria-live="polite">
      <div className={styles.voice}>
        <button type="button" className={styles.orb} disabled={busy||!!draft||voice.waiting}
          aria-label={voice.stream?"Finish recording":"Start voice input"} onClick={()=>void voice.listen(text=>void submitVoice.current(text))}>
          <VoiceOrb stream={voice.stream} playing={voice.phase==="Speaking"} large/>
          {voice.stream?<Square size={18}/>:<Mic size={19}/>}
        </button>
        <strong>{approval?"Awaiting approval":busy?"Working…":voice.phase}</strong>
        <small>{voice.stream?"Pause or tap again to send":"Tap the orb or type below · Voice replies"}</small>
        <div>
          <button type="button" aria-expanded={show} onClick={()=>setShow(!show)}><History size={15}/> History</button>
          {voice.phase!=="Ready"?<button type="button" onClick={voice.stop}><Square size={14}/> Stop</button>:
            <button type="button" disabled={!latest||busy} onClick={()=>latest&&void voice.say(narration(latest))}><RotateCcw size={14}/> Replay</button>}
        </div>
        {voice.notice&&<small role="alert">{voice.notice}</small>}
      </div>
      <details className={styles.controls}><summary>Controls & pairing</summary>
      <label><input type="checkbox" checked={remember} disabled={busy} onChange={e=>setRemember(e.target.checked)}/> Use recent conversation</label>
      <p>Sarvam uses six recent turns. Setup uses names from your last 40 desktop messages. Clear history to forget them.</p>
      <label>Control mode <select disabled={busy||!!draft} value={mode} onChange={e=>setMode(e.target.value)}>
        <option value="every">Ask every time</option><option value="changes">Ask for approval</option><option value="full">Full access</option>
      </select></label>
      <p>{mode==="every"?"Confirm each control and record lookup.":mode==="changes"?"Navigate and read automatically. Confirm changes and button clicks.":"Desktop and paired phone can act within your role without confirmation. No terminal access."}</p>
      {orgId&&<PhonePair key={orgId} orgId={orgId} run={run}/>}
      <div>
        <p>Describe your goal in one message. I’ll show each step as I work. Never send passwords or keys.</p>
        {(orgId?["Start all three simulators; open factory","List machines; list orders; list lessons","Turn on machine simulator","List the machines"]:["Create a workspace using my saved details","What setup details do you remember?"]).map(example =>
          <button className={styles.example} type="button" key={example} onClick={() => setMessage(example)}>{example}</button>
        )}
      </div></details>
      {show&&<>
      <div className={styles.memory}><small>{storageError?"Session only":"Last 40 turns · This browser"}</small>
      <button type="button" disabled={!history.length||busy} onClick={()=>setMemory({key,entries:[]})}>Clear history</button></div>
      {!history.length&&<p>No conversations yet.</p>}
      {history.map((entry, index) => <section key={index}>
        {entry.message && <p className={styles.prompt}>{entry.message}</p>}
        <p>{entry.reply}</p>
        {entry.rows && (entry.rows.length ? <ul>{entry.rows.map((row, i) => <li key={i}>{row}</li>)}</ul> : <p>No records found.</p>)}
        {entry.href?.startsWith("/") && !entry.href.startsWith("//") && <Link href={entry.href}>Open workspace view</Link>}
      </section>)}
      </>}
      {draft && <section className={styles.draft}>
        <strong>Review lesson before saving</strong>
        <label>Title<input value={draft.title} maxLength={120} onChange={event => setDraft({...draft, title:event.target.value})}/></label>
        <label>Content<textarea rows={5} value={draft.content} maxLength={1800} onChange={event => setDraft({...draft, content:event.target.value})}/></label>
        <div>
          <button type="button" disabled={busy || !draft.title.trim() || !draft.content.trim()} onClick={saveLesson}>Save for review</button>
          <button type="button" disabled={busy} onClick={() => { setDraft(null); setError(""); }}>Discard</button>
        </div>
      </section>}
      {!!queue.length&&<ol className={styles.progress}>{queue.map((task,i)=>
        <li key={i} aria-current={i===index?"step":undefined} data-done={i<index}>{i<index?"✓ ":""}{label(task)}</li>)}</ol>}
      <DemoUsage/>
      {busy&&!approval&&<button type="button" onClick={()=>cancel.current.abort()}>Stop workflow</button>}
      {busy && <p>{step||"Working…"}</p>}
      {approval&&<div><button onClick={()=>approval(true)}>Approve</button> <button onClick={()=>approval(false)}>Cancel</button></div>}
      {error && <p role="alert">{error}</p>}
    </div>
    <form className={styles.composer} onSubmit={e=>{e.preventDefault();if(!voice.stream&&!voice.waiting)void run(message);}}>
      <textarea aria-label="Ask the workspace assistant" placeholder="Ask about this workspace" rows={2}
        onKeyDown={e=>{if(e.key==="Enter"&&!e.shiftKey&&!e.nativeEvent.isComposing){e.preventDefault();e.currentTarget.form?.requestSubmit()}}} value={message} maxLength={2500} onChange={event => setMessage(event.target.value)}/>
      <button type="submit" aria-label="Send message" disabled={busy || !!draft || !!voice.stream || voice.waiting || !message.trim()}><ArrowUp size={18}/></button>
    </form>
  </aside>;
}
