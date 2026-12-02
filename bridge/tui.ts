import { Plugin } from "@opencode/plugin/tui"
import { mkdirSync, readFileSync, renameSync, writeFileSync, unlinkSync } from "node:fs"
import { join } from "node:path"
import { randomUUID } from "node:crypto"

export default Plugin.define({id:"local.gamebench", setup(c) {
  const dir=join(process.env.LOCALAPPDATA!, "AI-GameWorkbench")
  mkdirSync(dir,{recursive:true})
  const read=(n:string)=>{try{return JSON.parse(readFileSync(join(dir,n),"utf8"))}catch{return null}}
  const save=(n:string,v:unknown)=>{
    const t=join(dir,randomUUID()+".tmp");writeFileSync(t,JSON.stringify(v));renameSync(t,join(dir,n))
  }
  const del=(n:string)=>{try{unlinkSync(join(dir,n))}catch{}}
  const client=randomUUID(), pane=process.env.WEZTERM_PANE
  const origin=pane!==undefined ? {host:"wez",pane,socket:process.env.WEZTERM_UNIX_SOCKET||""}
    : {host:process.env.WT_SESSION?"wt":"unknown",wt:process.env.WT_SESSION||""}
  const pulse="client-"+client+".json", inbox="focus-"+client+".json"
  let last="",ack="",markedUntil=0
  function observe() {
    const r=c.ui.router.current()
    const id=r.type==="session"?r.sessionID:""
    if (id && (id!==last || !read("view-"+id+".json"))) save("view-"+id+".json",client)
    last=id
    return id
  }
  function root(id:string){return c.data.session.root(id)||id}
  // Two TUIs may display the same conversation. Prefer the client on which
  // the user submitted the prompt, not the most recently opened viewer.
  const onKey=(key:{name:string})=>{
    if(key.name==="return" || key.name==="enter"){
      const id=observe()
      if(id) save("input-"+id+".json",{client,time:Date.now()})
    }
  }
  c.renderer.keyInput.on("keypress",onKey)
  function emit(kind:string,id:string,eventID:string){
    const target=root(id)
    if(kind==="done" && target!==id) return
    observe()
    if((read("run-"+target+".json")||read("view-"+target+".json"))!==client) return
    const name="notify-"+eventID.replace(/[^a-zA-Z0-9_-]/g,"")+".json"
    save(name,{id:target,title:c.data.session.get(target)?.title||target,kind,source:"opencode",
      time:Date.now(),origin,marker:client,client})
  }
  const stops=[
    c.data.on("session.execution.started",ev=>{
      const id=ev.data.sessionID
      observe()
      const input=read("input-"+id+".json")
      const owner=input && Date.now()-input.time<15000 ? input.client : read("view-"+id+".json")
      if(owner===client) save("run-"+id+".json",client)
    }),
    c.data.on("session.execution.succeeded",ev=>emit("done",ev.data.sessionID,ev.id)),
    c.data.on("session.execution.failed",ev=>emit("error",ev.data.sessionID,ev.id)),
    c.data.on("permission.asked",ev=>emit("permission",ev.data.sessionID,ev.id)),
    c.data.on("form.created",ev=>emit("question",ev.data.form.sessionID,ev.id)),
  ]
  function tick(){
    const viewed=observe()
    save(pulse,{time:Date.now(),id:viewed,origin})
    const req=read(inbox)
    if(req && req.nonce!==ack && Date.now()-req.time<12000 && /^ses_[\w-]+$/.test(req.id)){
      if(viewed!==req.id){
        if(c.ui.tabs.enabled()) c.ui.tabs.focus(req.id)
        else c.ui.router.navigate({type:"session",sessionID:req.id})
      }
      if(observe()===req.id){
        ack=req.nonce;markedUntil=Date.now()+10000
        save("ack-"+client+".json",{nonce:ack,id:req.id})
      }
    }
    if(Date.now()<markedUntil){
      const label=(c.data.session.get(viewed)?.title||"OpenCode").replace(/[\x00-\x1f\x7f-\x9f]/g,"").slice(0,70)
      c.renderer.setTerminalTitle(`${label} [GB:${client}]`)
    } else if(markedUntil){
      markedUntil=0;c.renderer.setTerminalTitle("OC | "+(c.data.session.get(viewed)?.title||"OpenCode"))
    }
  }
  tick();const timer=setInterval(tick,550)
  return ()=>{clearInterval(timer);c.renderer.keyInput.off("keypress",onKey);stops.forEach(stop=>stop());del(pulse);del(inbox);del("ack-"+client+".json")}
}})
