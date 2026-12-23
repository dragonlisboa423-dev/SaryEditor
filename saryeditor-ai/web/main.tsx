import React, {useEffect, useRef, useState} from 'react'
import {createRoot} from 'react-dom/client'
import {
  Activity, Archive, AudioLines, Captions, Check, ChevronDown, Clapperboard, Code2,
  Download, Eye, Film, FlaskConical, FolderOpen, Image, Layers3, Maximize, Minus, Monitor, Music2, Pause,
  Play, Plus, Redo2, Scissors, Settings2, SkipBack, SkipForward, Sparkles, Star, Trash2, Undo2, Upload, X
} from 'lucide-react'
import './style.css'
import {GenerationStudio} from './GenerationStudio'
import type {Job, VideoRequest} from './GenerationStudio'
import {api} from './api'
import {ResourceLibrary, resourceKinds} from './ResourceLibrary'
import type {ResourceKind, SceneResources} from './ResourceLibrary'

type Kind = 'leaf' | 'graph' | 'motion' | 'image' | 'video'
type Scene = {title:string; subtitle:string; eyebrow:string; caption:string; narration:string; voice:'pt'|'en'; voice_speed:number; kind:Kind; accent:string; duration:number; trim:number; speed:number; media:string; resources?:SceneResources}
type Project = {title:string; ratio:string; fps:number; audio:string; volume:number; captions:boolean; scenes:Scene[]}
type Summary = {id:string; title:string}
type Asset = {id:string; name:string; kind:'image'|'video'|'audio'; duration:number; license:string; favorite:number}
type Diagnostics = {tools:Record<string,boolean>; os:string; cpu:number; piper_pt:boolean; disk:number}
type Revision = {id:number; at:string}
type Dock = 'resources' | 'media' | 'templates' | 'prompt' | 'code' | 'voice'
type Dialog = 'export' | 'settings' | 'history' | null

const initial:Project = {title:'Projeto sem título',ratio:'16:9',fps:24,audio:'',volume:.4,captions:true,scenes:[]}
const blankScene:Scene = {title:'Nova cena',subtitle:'',eyebrow:'',caption:'',narration:'',voice:'en',voice_speed:1,kind:'motion',accent:'#a78bfa',duration:4,trim:0,speed:1,media:''}
const kinds:Record<Kind,string> = {leaf:'Ilustração botânica',graph:'Gráfico cartesiano',motion:'Formas em movimento',image:'Imagem',video:'Vídeo'}
const demoItems = [
  {id:'saryquest', title:'Fotossíntese', brand:'SaryQuest', kind:'leaf', tag:'Ciência', info:'3 cenas · 18 s', icon:FlaskConical},
  {id:'trilhume', title:'A função quadrática', brand:'Trilhume', kind:'graph', tag:'Matemática', info:'3 cenas · 15 s', icon:Activity},
  {id:'sinal-de-valor', title:'Sinal de Valor', brand:'Motion graphics', kind:'motion', tag:'Publicidade', info:'3 cenas · 12 s', icon:Sparkles},
]
const timecode = (time:number) => {
  const s = Math.floor(time)
  return [Math.floor(s/60),s%60].map(v=>String(v).padStart(2,'0')).join(':') + '.' + String(Math.floor((time-s)*100)).padStart(2,'0')
}
const pretty = (data:Project, lang:string) => {
  let value = JSON.stringify(data,null,2)
  if (lang==='py') value = value.replace(/"(?:\\.|[^"\\])*"|true|false/g, t=>t==='true'?'True':t==='false'?'False':t)
  return lang==='py'?'PROJECT = '+value:lang==='json'?value:'export default '+value+';'
}
function highlight(source:string) {
  const tokens=source.split(/("(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|\b(?:PROJECT|export|default|True|False|true|false|null)\b|\b\d+(?:\.\d+)?\b)/g)
  return tokens.map((token,i)=>i%2===0?token:<span key={i} className={/^["']/.test(token)?'literal':/^\d/.test(token)?'numeric':'keyword'}>{token}</span>)
}
function download(name:string, contents:string) {
  const href=URL.createObjectURL(new Blob([contents],{type:'text/plain;charset=utf-8'}))
  const element=document.createElement('a')
  element.href=href; element.download=name; element.click()
  setTimeout(()=>URL.revokeObjectURL(href),1000)
}

type Section = 'generation' | 'library' | 'edit'
const sectionFromLocation=():Section=>window.location.hash==='#edicao'?'edit':
  window.location.hash==='#acervo'?'library':'generation'

function App() {
  const [section,setSection]=useState<Section>(sectionFromLocation)
  const [data,setData]=useState(initial)
  const [id,setId]=useState('')
  const [projects,setProjects]=useState<Summary[]>([])
  const [assets,setAssets]=useState<Asset[]>([])
  const [jobs,setJobs]=useState<Job[]>([])
  const [diag,setDiag]=useState<Diagnostics>()
  const [history,setHistory]=useState<Revision[]>([])
  const [undo,setUndo]=useState<Project[]>([])
  const [redo,setRedo]=useState<Project[]>([])
  const [index,setIndex]=useState(0)
  const [position,setPosition]=useState(0)
  const [playing,setPlaying]=useState(false)
  const [imageUrl,setImageUrl]=useState('')
  const [voiceClip,setVoiceClip]=useState<{key:string; url?:string; error?:string}>()
  const [dock,setDock]=useState<Dock>('templates')
  const [inspect,setInspect]=useState('scene')
  const [dialog,setDialog]=useState<Dialog>(null)
  const [notice,setNotice]=useState('')
  const [saved,setSaved]=useState('Abrindo projeto')
  const [format,setFormat]=useState('mp4')
  const [height,setHeight]=useState(720)
  const [zoom,setZoom]=useState(1)
  const [prompt,setPrompt]=useState('')
  const [models,setModels]=useState<string[]>([])
  const [model,setModel]=useState('')
  const [selectResources,setSelectResources]=useState(false)
  const [videoJob,setVideoJob]=useState('')
  const [renderingResources,setRenderingResources]=useState(false)
  const selectionContext=useRef({id,index,data})
  selectionContext.current={id,index,data}
  const [busy,setBusy]=useState(false)
  const [lang,setLang]=useState('js')
  const [code,setCode]=useState('')
  const [consoleText,setConsoleText]=useState('')
  const [query,setQuery]=useState('')
  const [favorites,setFavorites]=useState(false)
  const [dragIndex,setDragIndex]=useState<number|null>(null)
  const [leftSize,setLeftSize]=useState(260)
  const [rightSize,setRightSize]=useState(276)
  const mediaInput=useRef<HTMLInputElement>(null)
  const codeInput=useRef<HTMLInputElement>(null)
  const lineNumbers=useRef<HTMLDivElement>(null)
  const syntax=useRef<HTMLPreElement>(null)
  const stage=useRef<HTMLDivElement>(null)
  const video=useRef<HTMLVideoElement>(null)
  const sound=useRef<HTMLAudioElement>(null)
  const narration=useRef<HTMLAudioElement>(null)
  const saveQueue=useRef(Promise.resolve())
  const latestSave=useRef(0)

  const scene=data.scenes[index]
  const generatedVideo=jobs.find(job=>job.id===videoJob) ?? jobs.find(job=>job.format==='video3d')
  const videoJobs=jobs.filter(job=>job.format==='video3d')
  const total=data.scenes.reduce((sum, item)=>sum+item.duration,0)
  const starts=data.scenes.map((_,i)=>data.scenes.slice(0,i).reduce((sum,item)=>sum+item.duration,0))
  const localTime=Math.max(0,position-(starts[index]||0))
  const voiceKey=scene?.narration.trim()?JSON.stringify({
    narration:scene.narration.trim(),voice:scene.voice,voice_speed:scene.voice_speed,duration:scene.duration,
  }):''
  const voiceWaiting=!!voiceKey && voiceClip?.key!==voiceKey
  const voiceUrl=voiceClip?.key===voiceKey?voiceClip.url:undefined
  const voiceError=voiceClip?.key===voiceKey?voiceClip.error:undefined
  const running=section==='edit'&&playing&&!voiceWaiting
  const filteredAssets=assets.filter(item=>(!favorites||item.favorite)&&item.name.toLowerCase().includes(query.toLowerCase()))

  function navigate(next:Section) {
    window.location.hash={generation:'geracao',library:'acervo',edit:'edicao'}[next]
    setSection(next)
    setPlaying(false)
  }
  useEffect(()=>{
    function locationChanged(){
      setSection(sectionFromLocation())
      setPlaying(false)
    }
    window.addEventListener('hashchange',locationChanged)
    return ()=>window.removeEventListener('hashchange',locationChanged)
  },[])

  function alert(error:unknown) {setNotice(error instanceof Error?error.message:String(error))}
  function open(key:string, project:Project) {
    setId(key); setData(project); setIndex(0); setPosition(0); setPlaying(false)
    setUndo([]); setRedo([]); setSaved('Salvo localmente'); setCode(pretty(project,lang))
    localStorage.setItem('sary-project',key)
  }
  function load(key:string) {
    api<Project>('projects/'+key).then(project=>open(key,project)).catch(alert)
  }
  function refreshAssets() {return api<Asset[]>('assets').then(setAssets).catch(alert)}
  function refreshJobs() {return api<Job[]>('jobs').then(setJobs).catch(alert)}
  useEffect(()=>{
    api<Summary[]>('projects').then(items=>{
      setProjects(items)
      const recent=localStorage.getItem('sary-project')
      load(items.find(item=>item.id===recent)?.id || 'saryquest')
    }).catch(alert)
    refreshAssets()
    api<Diagnostics>('dependencies').then(setDiag).catch(alert)
    refreshJobs()
    const timer=setInterval(refreshJobs,1400)
    return ()=>clearInterval(timer)
  },[])
  useEffect(()=>{
    if (!notice) return
    const timer=setTimeout(()=>setNotice(''),6500)
    return ()=>clearTimeout(timer)
  },[notice])
  useEffect(()=>{
    if (section!=='edit'||!scene||scene.kind==='video') {setImageUrl(''); return}
    const controller=new AbortController()
    fetch('/api/preview',{
      method:'POST',headers:{'Content-Type':'application/json'},signal:controller.signal,
      body:JSON.stringify({project:data,index,time:Math.floor(localTime*5)/5}),
    }).then(async res=>{
      if (!res.ok) throw new Error((await res.json()).error)
      const blob=await res.blob()
      if (!controller.signal.aborted) setImageUrl(URL.createObjectURL(blob))
    }).catch(error=>{if(error.name!=='AbortError') alert(error)})
    return ()=>controller.abort()
  },[section,data,index,Math.floor(localTime*5)])
  useEffect(()=>()=>{if(imageUrl) URL.revokeObjectURL(imageUrl)},[imageUrl])
  useEffect(()=>{
    if (section!=='edit'||!voiceKey) return
    const controller=new AbortController()
    let objectUrl=''
    const timer=setTimeout(async ()=>{
      try {
        const response=await fetch('/api/voice/preview',{
          method:'POST',headers:{'Content-Type':'application/json'},body:voiceKey,signal:controller.signal,
        })
        if(!response.ok) throw new Error((await response.json()).error)
        const blob=await response.blob()
        if(!controller.signal.aborted) {
          objectUrl=URL.createObjectURL(blob)
          setVoiceClip({key:voiceKey,url:objectUrl})
        }
      } catch(error) {
        if(!controller.signal.aborted)
          setVoiceClip({key:voiceKey,error:error instanceof Error?error.message:String(error)})
      }
    },300)
    return ()=>{
      clearTimeout(timer);controller.abort()
      if(objectUrl) URL.revokeObjectURL(objectUrl)
      setVoiceClip(previous=>previous?.key===voiceKey?undefined:previous)
    }
  },[section,voiceKey])
  useEffect(()=>{
    if (!running) return
    let last=performance.now()
    const timer=setInterval(()=>{
      const now=performance.now()
      const elapsed=(now-last)/1000
      setPosition(previous=>Math.min(total,previous+elapsed))
      last=now
    },40)
    return ()=>clearInterval(timer)
  },[running,total])
  useEffect(()=>{
    if (!playing) return
    if (position>=total) {setPlaying(false);return}
    let next=starts.findIndex((start,i)=>position>=start && position<start+data.scenes[i].duration)
    if(next>=0 && next!==index) setIndex(next)
  },[position,playing])
  useEffect(()=>{
    const item=video.current
    if (!item || !scene) return
    const expected=scene.trim+localTime*scene.speed
    if (Math.abs(item.currentTime-expected)>.35 || !running) {
      if(Number.isFinite(item.duration)) item.currentTime=Math.min(expected,item.duration)
    }
    item.playbackRate=scene.speed
    if(running && item.paused && !item.ended) item.play().catch(()=>{})
    else if(!running) item.pause()
  },[scene,position,running])
  useEffect(()=>{
    const item=sound.current
    if (!item) return
    item.volume=data.volume
    const sought=Number.isFinite(item.duration)&&item.duration>0 ? position%item.duration : 0
    if(Math.abs(item.currentTime-sought)>.35 || !running) item.currentTime=sought
    if(running && item.paused) item.play().catch(()=>{})
    else if(!running) item.pause()
  },[position,running,data.volume,data.audio])
  useEffect(()=>{
    const item=narration.current
    if(!item || !Number.isFinite(item.duration)) return
    const sought=Math.min(localTime,item.duration)
    if(Math.abs(item.currentTime-sought)>.25 || !running) item.currentTime=sought
  },[localTime,running,voiceUrl])
  useEffect(()=>{
    const item=narration.current
    if(!item) return
    if(running) item.play().catch(error=>{
      if(error.name!=='AbortError') alert('O navegador não conseguiu reproduzir a narração.')
    })
    else item.pause()
  },[running,voiceUrl])

  function persist(value:Project) {
    setData(value)
    if(!id) return
    setSaved('Salvando…')
    const version=++latestSave.current
    saveQueue.current=saveQueue.current.then(async ()=>{
      await api('projects/save',{id,data:value})
      setProjects(items=>items.map(item=>item.id===id?{...item,title:value.title}:item))
      if(version===latestSave.current) setSaved('Salvo localmente')
    }).catch(error=>{if(version===latestSave.current)setSaved('Falha ao salvar');alert(error)})
  }
  function change(value:Project) {
    setUndo(previous=>[...previous.slice(-49),data]);setRedo([]);persist(value)
  }
  function editScene(values:Partial<Scene>) {
    change({...data,scenes:data.scenes.map((item,i)=>i===index?{...item,...values}:item)})
  }
  function undoEdit() {
    const previous=undo.at(-1)
    if (!previous) return
    setUndo(undo.slice(0,-1));setRedo([...redo,data]);setPlaying(false);setIndex(Math.min(index,previous.scenes.length-1))
    persist(previous)
  }
  function redoEdit() {
    const next=redo.at(-1)
    if (!next) return
    setRedo(redo.slice(0,-1));setUndo([...undo,data]);setPlaying(false);setIndex(Math.min(index,next.scenes.length-1))
    persist(next)
  }
  function select(i:number) {
    setIndex(i);setPosition(starts[i]||0);setPlaying(false)
  }
  function scrub(value:number) {
    const next=starts.findIndex((start,i)=>value>=start && value<start+data.scenes[i].duration)
    setIndex(next===-1?Math.max(0,data.scenes.length-1):next);setPosition(value)
  }
  function togglePlay() {
    if (!scene) return
    if (position>=total) {setPosition(0);setIndex(0)}
    setPlaying(!playing)
  }
  function addScene(item:Scene=blankScene) {
    if(data.scenes.length>=80){alert('O editor comporta até 80 cenas por projeto.');return}
    change({...data,scenes:[...data.scenes,item]});setIndex(data.scenes.length);setPosition(total);setPlaying(false)
  }
  function split() {
    if(!scene || localTime<.25 || localTime>scene.duration-.25) {
      alert('Posicione o cursor pelo menos 0,25 s antes e depois do corte.');return
    }
    const cut=Math.round(localTime*100)/100
    const first={...scene,duration:cut}
    const second={...scene,duration:Math.round((scene.duration-cut)*100)/100,trim:scene.trim+(scene.kind==='video'?cut*scene.speed:0)}
    change({...data,scenes:[...data.scenes.slice(0,index),first,second,...data.scenes.slice(index+1)]})
    setIndex(index+1);setPlaying(false)
  }
  function removeScene() {
    if(data.scenes.length<=1) {alert('O projeto precisa manter pelo menos uma cena.');return}
    if(!confirm('Remover esta cena da linha do tempo?')) return
    change({...data,scenes:data.scenes.filter((_,i)=>i!==index)})
    select(Math.max(0,index-1))
  }
  function moveScene(to:number) {
    if(dragIndex===null||dragIndex===to)return
    const scenes=[...data.scenes]
    const [item]=scenes.splice(dragIndex,1);scenes.splice(to,0,item)
    change({...data,scenes});setIndex(to)
    setPosition(scenes.slice(0,to).reduce((time,s)=>time+s.duration,0));setDragIndex(null);setPlaying(false)
  }
  useEffect(()=>{
    if(section!=='edit')return
    const keyboard=(event:KeyboardEvent)=>{
      const element=event.target as HTMLElement
      if (['INPUT','TEXTAREA','SELECT','BUTTON','A'].includes(element?.tagName) || dialog) return
      if(event.code==='Space'){event.preventDefault();togglePlay()}
      if((event.ctrlKey||event.metaKey)&&event.key.toLowerCase()==='z'){event.preventDefault();event.shiftKey?redoEdit():undoEdit()}
      if(event.key==='ArrowLeft'&&index>0){event.preventDefault();select(index-1)}
      if(event.key==='ArrowRight'&&index<data.scenes.length-1){event.preventDefault();select(index+1)}
    }
    window.addEventListener('keydown',keyboard)
    return ()=>window.removeEventListener('keydown',keyboard)
  })
  function switchDock(value:Dock) {
    setDock(value)
    if(value==='code'){setCode(pretty(data,lang));setConsoleText('')}
  }
  async function createProject(value:Project) {
    const result=await api<{id:string;data:Project}>('projects/new',{data:value})
    setProjects(items=>[{id:result.id,title:result.data.title},...items])
    open(result.id,result.data)
  }
  async function upload(files:FileList|null) {
    if(!files)return
    setBusy(true)
    try{
      for(const file of Array.from(files)){
        const result=await fetch('/api/assets/upload',{method:'POST',headers:{
          'Content-Type':'application/octet-stream','X-Asset-Name':encodeURIComponent(file.name),
        },body:file})
        const output=await result.json()
        if(!result.ok)throw new Error(output.error)
      }
      await refreshAssets();setDock('media');setNotice('Mídia importada.')
    }catch(error){alert(error)}
    finally{setBusy(false);if(mediaInput.current)mediaInput.current.value=''}
  }
  async function assetSettings(asset:Asset) {
    const license=window.prompt('Licença ou origem deste recurso',asset.license)
    if(license===null)return
    try {await api('assets/update',{...asset,license});await refreshAssets()}catch(error){alert(error)}
  }
  async function listModels(){
    try {const items=await api<string[]>('models');setModels(items);setModel(items[0]||'');if(!items.length)alert('Instale um modelo no Ollama para começar.')}
    catch(error){alert(error)}
  }
  async function generateVideo(request:VideoRequest){
    setBusy(true)
    try {
      const result=await api<{id:string}>('generate/video',request)
      setVideoJob(result.id)
      await refreshJobs()
    } catch(error) {alert(error)}
    finally {setBusy(false)}
  }
  async function openGeneratedVideo(key:string){
    try {
      const [generated,items]=await Promise.all([api<Project>('projects/'+key),api<Summary[]>('projects')])
      setProjects(items)
      open(key,generated)
      navigate('edit')
      await refreshAssets()
    } catch(error) {alert(error)}
  }
  async function generate(){
    setBusy(true)
    try{
      const created=await api<Project>('generate',{prompt,model,select_resources:selectResources})
      await createProject(created);setNotice('Projeto criado a partir do roteiro local.')
    }catch(error){alert(error)}
    finally{setBusy(false)}
  }
  async function suggestSceneResources() {
    const target={id,index,data}
    setBusy(true)
    try {
      const result=await api<Project>('resources/select',{project:{...data,scenes:[scene]},model})
      const current=selectionContext.current
      if(current.id!==target.id || current.index!==target.index || current.data!==target.data) {
        setNotice('A cena mudou durante a seleção. Execute a seleção novamente.')
        return
      }
      const resources=result.scenes[0].resources
      if(resources) editScene({resources})
      setNotice(resources?'Seleção da biblioteca concluída.':'A IA não encontrou recursos relevantes para a cena.')
    } catch(error) {alert(error)}
    finally {setBusy(false)}
  }
  async function renderResources() {
    setRenderingResources(true)
    try {
      await api<Asset>('resources/render',{project:data,index})
      await refreshAssets()
      switchDock('media')
      setNotice('Composição 3D adicionada à biblioteca de mídia.')
    } catch(error) {alert(error)}
    finally {setRenderingResources(false)}
  }
  async function applyCode() {
    try{
      const updated=await api<Project>('code',{source:code,language:lang})
      change(updated);setIndex(0);setPosition(0);setPlaying(false);setConsoleText('Composição validada e aplicada ao projeto.')
    }catch(error){setConsoleText(error instanceof Error?error.message:String(error))}
  }
  async function exportVideo(){
    setBusy(true)
    try{
      await saveQueue.current
      await api('render',{project:data,format,height})
      setNotice('Exportação adicionada à fila.');await refreshJobs()
    }catch(error){alert(error)}
    finally{setBusy(false)}
  }
  function resize(event:React.PointerEvent<HTMLDivElement>, side:'left'|'right'){
    const start=event.clientX
    const before=side==='left'?leftSize:rightSize
    const target=event.currentTarget
    target.setPointerCapture(event.pointerId)
    const move=(e:PointerEvent)=>{
      const size=Math.max(210,Math.min(370,before+(e.clientX-start)*(side==='left'?1:-1)))
      if(side==='left')setLeftSize(size);else setRightSize(size)
    }
    const stop=()=>{target.removeEventListener('pointermove',move)}
    target.addEventListener('pointermove',move)
    target.addEventListener('lostpointercapture',stop,{once:true})
  }

  return <div className="app" style={{'--dock':leftSize+'px','--inspect':rightSize+'px'} as React.CSSProperties}>
    <header className="top">
      <div className="brand"><span className="logo"><Layers3 size={20} strokeWidth={2.4}/></span><span>SaryEditor <b>AI</b></span></div>
      <nav className="studio-nav" aria-label="Áreas do estúdio">
        <button aria-current={section==='generation'?'page':undefined} onClick={()=>navigate('generation')}><Sparkles size={15}/> Geração</button>
        <button aria-current={section==='library'?'page':undefined} onClick={()=>navigate('library')}><Archive size={15}/> Acervo</button>
        <button aria-current={section==='edit'?'page':undefined} onClick={()=>navigate('edit')}><Scissors size={15}/> Edição</button>
      </nav>
      {section==='edit'&&<div className="project-switch"><FolderOpen size={15}/><select aria-label="Projeto aberto" value={id} onChange={e=>load(e.target.value)}>
        {!id&&<option value="">Abrindo…</option>}{projects.map(item=><option key={item.id} value={item.id}>{item.title}</option>)}
      </select><ChevronDown size={13}/></div>}
      <div className="top-actions">{section==='edit'&&<span className="saved"><span className={saved==='Salvo localmente'?'green-dot':'muted-dot'}/>{saved}</span>}
        <button className="icon top-settings" title="Configurações" aria-label="Configurações" onClick={()=>setDialog('settings')}><Settings2 size={17}/></button>
        {section==='edit'&&<button className="primary export" onClick={()=>setDialog('export')} disabled={!scene}><Download size={16}/>Exportar</button>}
      </div>
    </header>
    {section==='generation'?<GenerationStudio prompt={prompt} onPrompt={setPrompt}
      jobs={videoJobs} selected={generatedVideo} onSelect={setVideoJob} onGenerate={generateVideo}
      onCancel={key=>api('render/cancel',{id:key}).then(refreshJobs).catch(alert)}
      onOpen={openGeneratedVideo} busy={busy}/>:section==='library'?<main className="generation" aria-label="Acervo">
        <div className="generation-wrap">
          <div className="generation-title"><Archive size={27}/><div><h1>Acervo</h1>
            <p>Modelos, cenários e objetos criados no workspace.</p></div></div>
          <ResourceLibrary active pageLayout/>
        </div>
      </main>:<main className="workspace">
      <nav className="rail" aria-label="Estúdios">
        {([
          ['templates','Modelos',Layers3],['media','Mídia',FolderOpen],['prompt','Roteiro',Sparkles],
          ['resources','Recursos',Archive],['code','Código',Code2],['voice','Voz',AudioLines],
        ] as const).map(([value,label,Icon])=><button key={value} className={dock===value?'rail-button active':'rail-button'} onClick={()=>switchDock(value)}>
          <Icon size={19}/><span>{label}</span></button>)}
        <button className="rail-button rail-bottom" onClick={()=>setDialog('export')}><Clapperboard size={19}/><span>Render</span></button>
      </nav>
      <aside className="dock">
        <div className="dock-heading"><h2>{({templates:'Modelos',media:'Biblioteca',resources:'Recursos 3D',prompt:'Prompt para vídeo',code:'Composição por código',voice:'Voz e áudio'})[dock]}</h2>
          {(dock==='templates'||dock==='media')&&<button className="icon" title={dock==='media'?'Importar mídia':'Novo projeto'} aria-label={dock==='media'?'Importar mídia':'Novo projeto'} onClick={()=>{
            if(dock==='media')mediaInput.current?.click()
            else createProject({...initial,scenes:[blankScene]}).catch(alert)
          }}><Plus size={17}/></button>}</div>
        {dock==='templates'&&<div className="dock-content">
          <div className="section-label">PROJETOS DEMONSTRATIVOS</div>
          {demoItems.map(item=><button key={item.id} className={'demo '+(id===item.id?'chosen':'')} onClick={()=>load(item.id)}>
            <div className={'demo-art '+item.kind}><item.icon size={30} strokeWidth={1.27}/><span>{item.tag}</span></div>
            <div className="demo-copy"><strong>{item.title}</strong><small>{item.brand} <i/> {item.info}</small></div>
          </button>)}
          <button className="secondary wide" onClick={()=>createProject({...initial,scenes:[blankScene]}).catch(alert)}><Plus size={15}/> Novo projeto</button>
        </div>}
        {dock==='media'&&<div className="dock-content form">
          <button className="secondary wide" disabled={busy} onClick={()=>mediaInput.current?.click()}><Upload size={16}/> Importar mídia</button>
          <div className="search-row"><input placeholder="Buscar na biblioteca" aria-label="Buscar mídia" value={query} onChange={e=>setQuery(e.target.value)}/>
            <button title="Mostrar favoritos" className={'icon '+(favorites?'selected':'')} onClick={()=>setFavorites(!favorites)}><Star size={16}/></button></div>
          {!filteredAssets.length&&<p className="muted">Importe imagens, vídeos ou faixas de áudio para usar no projeto.</p>}
          {filteredAssets.map(asset=><article className="asset" key={asset.id}>
            <div className="asset-bar">{asset.kind==='image'?<Image size={17}/>:asset.kind==='video'?<Film size={17}/>:<Music2 size={17}/>}
            <strong title={asset.name}>{asset.name}</strong>
            <button className={'icon '+(asset.favorite?'selected':'')} title="Favorito" onClick={()=>api('assets/update',{...asset,favorite:!asset.favorite}).then(refreshAssets).catch(alert)}><Star size={13}/></button></div>
            <div className="asset-buttons"><button className="text-button" onClick={()=>assetSettings(asset)}>{asset.license?'Editar licença':'Registrar licença'}</button>
            <button className="text-button accent" onClick={()=>asset.kind==='audio'?change({...data,audio:asset.id}):addScene({...blankScene,title:asset.name.slice(0,90),kind:asset.kind,media:asset.id,duration:asset.kind==='image'?4:Math.min(300,asset.duration)})}>Adicionar</button></div>
          </article>)}
        </div>}
        <ResourceLibrary active={dock==='resources'} attached={scene ? scene.resources ?? {} : undefined}
          onImport={(kind, resource)=>editScene({resources:{...scene.resources,[kind]:resource}})}/>
        {dock==='prompt'&&<div className="dock-content form">
          <label>Instruções<textarea rows={7} aria-label="Instruções do vídeo" placeholder="Ex.: uma aranha subindo em uma árvore com um passarinho olhando." value={prompt} onChange={e=>setPrompt(e.target.value)}/></label>
          <label>Modelo Ollama para roteiro<select value={model} onChange={e=>setModel(e.target.value)}><option value="">Selecione um modelo</option>{models.map(name=><option key={name}>{name}</option>)}</select></label>
          <button className="secondary wide" onClick={listModels}>Buscar modelos locais</button>
          <button className="secondary wide" disabled={busy||!model||!scene} onClick={suggestSceneResources}>
            <Sparkles size={15}/> Selecionar recursos para esta cena
          </button>
          <label className="check"><input type="checkbox" checked={selectResources}
            onChange={event=>setSelectResources(event.target.checked)}/> Selecionar recursos da biblioteca offline</label>
          <button className="primary wide" disabled={busy||!prompt.trim()||!model} onClick={generate}><Sparkles size={15}/>{busy?'Gerando…':'Gerar roteiro'}</button>
        </div>}
        {dock==='code'&&<div className="dock-content form code-dock">
          <label>Linguagem<select value={lang} onChange={e=>{setLang(e.target.value);setCode(pretty(data,e.target.value))}}><option value="js">JavaScript</option><option value="ts">TypeScript</option><option value="py">Python</option><option value="json">JSON / Sary</option></select></label>
          <div className="code-editor"><div className="line-numbers" ref={lineNumbers} aria-hidden>{code.split('\n').map((_,i)=><div key={i}>{i+1}</div>)}</div>
            <div className="code-source"><pre ref={syntax} aria-hidden="true">{highlight(code)}{'\n'}</pre>
              <textarea aria-label="Código da composição" wrap="off" spellCheck={false} value={code} onScroll={e=>{
                if(lineNumbers.current)lineNumbers.current.scrollTop=e.currentTarget.scrollTop
                if(syntax.current){syntax.current.scrollTop=e.currentTarget.scrollTop;syntax.current.scrollLeft=e.currentTarget.scrollLeft}
              }} onChange={e=>setCode(e.target.value)}/></div></div>
          <div className="button-row"><button className="secondary" onClick={()=>codeInput.current?.click()}><Upload size={14}/> Abrir</button>
          <button className="secondary" onClick={()=>download('composicao.'+lang,code)}><Download size={14}/> Salvar</button></div>
          <button className="primary wide" onClick={applyCode}><Play size={14}/> Validar e aplicar</button>
          <label>Console<output className="console">{consoleText||'Aguardando validação da composição.'}</output></label>
        </div>}
        {dock==='voice'&&<div className="dock-content form">
          <label>Idioma da narração<select value={scene?.voice||'en'} onChange={e=>editScene({voice:e.target.value as Scene['voice']})}>
            <option value="en">Inglês · Flite</option><option value="pt">Português{diag?.piper_pt?' · Piper':diag?.tools['espeak-ng']?' · eSpeak NG':''}</option></select></label>
          <label>Narração da cena<textarea rows={5} maxLength={1000} value={scene?.narration||''} onChange={e=>editScene({narration:e.target.value})}/></label>
          <label>Velocidade da fala <span>{scene?.voice_speed||1}×</span><input type="range" min=".5" max="2" step=".1" value={scene?.voice_speed||1} onChange={e=>editScene({voice_speed:+e.target.value})}/></label>
          {scene?.caption && !scene.narration.trim() && <button className="secondary wide"
            onClick={()=>editScene({narration:scene.caption})}>Usar legenda como narração</button>}
          <button className="secondary wide" disabled={!voiceKey||voiceWaiting||!!voiceError}
            onClick={()=>{select(index);setPlaying(true)}}><Play size={14}/> Ouvir narração</button>
          {voiceWaiting&&<p className="muted" role="status">Preparando narração…</p>}
          {voiceError&&<p className="muted" role="alert">{voiceError}</p>}
          {scene?.voice==='pt' && diag && !diag.piper_pt && !diag.tools['espeak-ng'] && !voiceError &&
            <p className="muted">Configure a voz Piper ou instale eSpeak NG para narrar em português.</p>}
          <label>Trilha do projeto<select value={data.audio} onChange={e=>change({...data,audio:e.target.value})}><option value="">Sem trilha</option>{assets.filter(asset=>asset.kind==='audio').map(asset=><option value={asset.id} key={asset.id}>{asset.name}</option>)}</select></label>
          <label>Volume da trilha <span>{Math.round(data.volume*100)}%</span><input type="range" min="0" max="1" step=".01" value={data.volume} onChange={e=>change({...data,volume:+e.target.value})}/></label>
        </div>}
        <div className="resize right-edge" onPointerDown={e=>resize(e,'left')}/>
      </aside>

      <section className="preview">
        <div className="panel-head"><div><Monitor size={15}/><strong>Pré-visualização</strong></div><div className="preview-tools"><span>{data.ratio}</span>
          <button className="icon" aria-label="Tela cheia" title="Tela cheia" onClick={()=>stage.current?.requestFullscreen().catch(alert)}><Maximize size={15}/></button></div></div>
        <div className="preview-space" ref={stage}>
          <div className={'viewport ratio-'+data.ratio.replace(':','-')} style={{aspectRatio:data.ratio.replace(':',' / ')}}>
            {scene?.kind==='video'?<video key={scene.media} ref={video} src={'/media/'+scene.media} preload="metadata" muted={!!voiceUrl}
              onError={()=>alert('O navegador não conseguiu reproduzir este vídeo.')} onLoadedMetadata={e=>{e.currentTarget.currentTime=scene.trim}}/>:
              imageUrl?<img src={imageUrl} alt={scene?.title||'Composição'}/>:<div className="stage-empty"><Film size={30}/></div>}
            {data.captions&&playing&&scene?.caption&&<span className="stage-caption">{scene.caption}</span>}
          </div>
        </div>
        <div className="transport">
          <span className="clock"><b>{timecode(position)}</b><i>/</i>{timecode(total)}</span>
          <div className="transport-buttons">
            <button className="icon" title="Cena anterior" aria-label="Cena anterior" onClick={()=>select(Math.max(0,index-1))}><SkipBack size={16}/></button>
            <button className="play" title={playing?'Pausar':'Reproduzir'} aria-label={playing?'Pausar':'Reproduzir'} onClick={togglePlay}>{playing?<Pause size={17} fill="currentColor"/>:<Play size={17} fill="currentColor"/>}</button>
            <button className="icon" title="Próxima cena" aria-label="Próxima cena" onClick={()=>select(Math.min(data.scenes.length-1,index+1))}><SkipForward size={16}/></button>
          </div>
          <span className="quality">{data.fps} FPS</span>
        </div>
        {data.audio&&<audio ref={sound} src={'/media/'+data.audio} loop
          onError={()=>alert('O navegador não conseguiu reproduzir a trilha.')} />}
        {voiceUrl&&<audio key={voiceUrl} ref={narration} src={voiceUrl} preload="auto"
          aria-label="Narração da prévia" />}
        {playing&&voiceWaiting&&dock!=='voice'&&<p className="muted" role="status">Preparando narração…</p>}
        {playing&&voiceError&&dock!=='voice'&&<p className="muted" role="status">{voiceError}</p>}
      </section>

      <aside className="inspector">
        <div className="resize left-edge" onPointerDown={e=>resize(e,'right')}/>
        <div className="panel-head"><div><Settings2 size={15}/><strong>Inspetor</strong></div></div>
        <div className="tabs"><button className={inspect==='scene'?'active':''} onClick={()=>setInspect('scene')}>Cena</button>
          <button className={inspect==='project'?'active':''} onClick={()=>setInspect('project')}>Projeto</button></div>
        {inspect==='scene'&&scene&&<div className="inspector-body form" key={index}>
          <div className="inspector-title"><div className={'scene-badge '+scene.kind}><Clapperboard size={17}/></div><div><strong>Cena {String(index+1).padStart(2,'0')}</strong><small>{kinds[scene.kind]}</small></div></div>
          <label>Título<input value={scene.title} maxLength={90} onChange={e=>editScene({title:e.target.value})}/></label>
          <label>Subtítulo<input value={scene.subtitle} maxLength={180} onChange={e=>editScene({subtitle:e.target.value})}/></label>
          <div className="fields-row"><label>Duração (s)<input key={scene.duration} type="number" defaultValue={scene.duration} min=".25" max="300" step=".25" onBlur={e=>{const n=+e.currentTarget.value;if(n>=.25&&n<=300&&n!==scene.duration)editScene({duration:n});else e.currentTarget.value=String(scene.duration)}}/></label>
          <label>Cor de destaque<div className="color-field"><input aria-label="Cor de destaque" type="color" value={scene.accent} onChange={e=>editScene({accent:e.target.value})}/><span>{scene.accent.toUpperCase()}</span></div></label></div>
          {!scene.media&&<label>Motor de cena<select value={scene.kind} onChange={e=>editScene({kind:e.target.value as Kind})}>
            <option value="leaf">Ilustração botânica</option><option value="graph">Gráfico cartesiano</option><option value="motion">Formas em movimento</option></select></label>}
          {scene.kind==='video'&&<div className="fields-row">
            <label>Início (s)<input type="number" min="0" max="86400" step=".1" defaultValue={scene.trim} onBlur={e=>{const n=+e.currentTarget.value;if(n>=0&&n<=86400&&n!==scene.trim)editScene({trim:n})}}/></label>
            <label>Velocidade<input type="number" min=".25" max="4" step=".25" defaultValue={scene.speed} onBlur={e=>{const n=+e.currentTarget.value;if(n>=.25&&n<=4&&n!==scene.speed)editScene({speed:n})}}/></label></div>}
          <label>Identificação visual<input value={scene.eyebrow||''} maxLength={45} onChange={e=>editScene({eyebrow:e.target.value})}/></label>
          <label>Legenda<textarea rows={2} value={scene.caption} maxLength={500} onChange={e=>editScene({caption:e.target.value})}/></label>
          {!!Object.keys(scene.resources ?? {}).length && <div className="form">
            {Object.entries(scene.resources ?? {}).map(([kind, resource])=><div className="resource-choice" key={kind}>
              <button className="text-button" title={resource} onClick={()=>switchDock('resources')}>{resourceKinds[kind as ResourceKind]}</button>
              <button className="text-button" aria-label={`Remover ${resourceKinds[kind as ResourceKind]}`} onClick={()=>{
                const resources={...scene.resources};delete resources[kind as ResourceKind];editScene({resources})
              }}>Remover</button>
            </div>)}
            <button className="secondary wide" disabled={renderingResources} onClick={renderResources}>
              {renderingResources?'Blender renderizando…':'Renderizar imagem no Blender'}
            </button>
          </div>}
          <button className="text-button danger" onClick={removeScene}><Trash2 size={14}/> Remover cena</button>
        </div>}
        {inspect==='project'&&<div className="inspector-body form">
          <label>Nome do projeto<input value={data.title} maxLength={90} onChange={e=>change({...data,title:e.target.value})}/></label>
          <label>Proporção<select value={data.ratio} onChange={e=>change({...data,ratio:e.target.value})}><option>16:9</option><option>9:16</option><option>1:1</option></select></label>
          <label>Quadros por segundo<select value={data.fps} onChange={e=>change({...data,fps:+e.target.value})}>{[12,15,24,25,30,48,50,60].map(value=><option key={value}>{value}</option>)}</select></label>
          <label className="check"><input type="checkbox" checked={data.captions} onChange={e=>change({...data,captions:e.target.checked})}/> Legendas na composição</label>
          <button className="secondary wide" onClick={()=>api<Revision[]>('history/'+id).then(items=>{setHistory(items);setDialog('history')}).catch(alert)}>Histórico de revisões</button>
        </div>}
      </aside>

      <section className="timeline">
        <div className="timeline-head"><div className="timeline-title"><Layers3 size={16}/><strong>Linha do tempo</strong><span>{data.scenes.length} cenas</span></div>
          <div className="timeline-edit"><button className="icon" title="Desfazer" aria-label="Desfazer" disabled={!undo.length} onClick={undoEdit}><Undo2 size={17}/></button>
            <button className="icon" title="Refazer" aria-label="Refazer" disabled={!redo.length} onClick={redoEdit}><Redo2 size={17}/></button><i/>
            <button className="icon" title="Dividir no cursor" aria-label="Dividir no cursor" onClick={split}><Scissors size={16}/></button>
            <button className="secondary add-scene" onClick={()=>addScene()}><Plus size={15}/> Adicionar cena</button></div>
          <div className="timeline-zoom"><button className="icon" title="Reduzir zoom" aria-label="Reduzir zoom" onClick={()=>setZoom(Math.max(.5,zoom-.25))}><Minus size={15}/></button>
            <input aria-label="Zoom da linha do tempo" type="range" min=".5" max="3" step=".25" value={zoom} onChange={e=>setZoom(+e.target.value)}/>
            <button className="icon" title="Aumentar zoom" aria-label="Aumentar zoom" onClick={()=>setZoom(Math.min(3,zoom+.25))}><Plus size={15}/></button></div></div>
        <div className="timeline-main">
          <div className="track-labels"><div className="track-spacer"><Eye size={14}/></div><div><Film size={15}/> Vídeo</div><div><Music2 size={15}/> Áudio</div><div><Captions size={15}/> Legendas</div></div>
          <div className="track-scroll"><div className="track-content" style={{minWidth: Math.max(400,total*35*zoom),width:Math.max(78,zoom*78)+'%'}}>
            <div className="ruler" onClick={e=>{const rect=e.currentTarget.getBoundingClientRect();scrub((e.clientX-rect.left)/rect.width*total)}}>
              {Array.from({length:7},(_,i)=><span key={i} style={{left:i*100/6+'%'}}>{timecode(total*i/6).slice(0,5)}</span>)}</div>
            <div className="track clips">{data.scenes.map((item,i)=><button
              draggable key={i} onDragStart={()=>setDragIndex(i)} onDragEnd={()=>setDragIndex(null)} onDragOver={e=>e.preventDefault()} onDrop={e=>{e.preventDefault();moveScene(i)}}
              onClick={()=>select(i)} className={'clip '+item.kind+(i===index?' current':'')} style={{width:item.duration/total*100+'%'}}>
              <span>{String(i+1).padStart(2,'0')}</span><strong>{item.title}</strong></button>)}</div>
            <div className="track audio-track">{data.audio?<button className="audio-chip" onClick={()=>switchDock('voice')}><AudioLines size={14}/>{assets.find(x=>x.id===data.audio)?.name||'Trilha sonora'}</button>:
              data.scenes.map((item,i)=><div className="audio-slot" key={i} style={{width:item.duration/total*100+'%'}}>{item.narration&&<button className="audio-chip" onClick={()=>{select(i);switchDock('voice')}}><AudioLines size={14}/> Narração</button>}</div>)}
              {!data.audio&&!data.scenes.some(s=>s.narration)&&<button className="empty-track" onClick={()=>switchDock('voice')}><Plus size={13}/> Adicionar áudio</button>}</div>
            <div className="track caption-track">{data.scenes.map((item,i)=><div key={i} style={{width:item.duration/total*100+'%'}}>
              {item.caption&&<button onClick={()=>{select(i);setInspect('scene')}}><Captions size={13}/>{item.caption}</button>}</div>)}</div>
            <div className="playhead" style={{left:(total?position/total*100:0)+'%'}}/>
          </div></div>
        </div>
      </section>
    </main>}
    <footer><span><span className="green-dot"/> Workspace local</span><span>Motor procedural <i/> FFmpeg {diag ? (diag.tools.ffmpeg ? 'disponível' : 'ausente') : 'a verificar'}</span></footer>
    <input ref={mediaInput} type="file" hidden multiple accept="image/png,image/jpeg,image/webp,video/mp4,video/webm,video/quicktime,.mkv,.wav,.mp3,.ogg,.flac,.m4a" onChange={e=>upload(e.target.files)}/>
    <input ref={codeInput} type="file" hidden accept=".js,.ts,.py,.json,.sary" onChange={async e=>{
      const file=e.target.files?.[0];if(!file)return
      try {const ext=file.name.split('.').at(-1)||'json';setLang(ext==='sary'?'json':ext);setCode(await file.text())}
      catch(error){alert(error)} finally {if(codeInput.current)codeInput.current.value=''}
    }}/>
    {notice&&<div role="status" className="toast"><span>{notice}</span><button className="icon" aria-label="Fechar aviso" onClick={()=>setNotice('')}><X size={16}/></button></div>}
    {dialog&&<div className="overlay" onMouseDown={e=>{if(e.target===e.currentTarget)setDialog(null)}}>
      <section className="modal" role="dialog" aria-modal="true" aria-label={dialog==='export'?'Exportar':dialog==='history'?'Histórico':'Configurações'}>
        <div className="modal-head"><h2>{dialog==='export'?'Render Studio':dialog==='history'?'Histórico de revisões':'Diagnóstico local'}</h2>
          <button className="icon" title="Fechar" aria-label="Fechar" onClick={()=>setDialog(null)}><X size={20}/></button></div>
        {dialog==='export'&&<>
          <div className="form modal-form">
            <div className="fields-row"><label>Formato<select value={format} onChange={e=>setFormat(e.target.value)}>
              {Object.entries({mp4:'MP4',webm:'WebM',gif:'GIF',png:'Sequência PNG (.zip)',wav:'WAV',sary:'Projeto editável',srt:'Legendas SRT'}).map(([value,label])=><option key={value} value={value}>{label}</option>)}</select></label>
              <label>Resolução<select value={height} disabled={['sary','srt','wav'].includes(format)} onChange={e=>setHeight(+e.target.value)}>
                {[360,720,1080,1440,2160].map(value=><option key={value} value={value}>{value===2160?'4K':value+'p'}</option>)}</select></label></div>
            <button className="primary wide" disabled={busy||!scene} onClick={exportVideo}><Download size={16}/> Adicionar à fila</button>
          </div>
          <div className="job-list"><h3>Fila e histórico</h3>
          {!jobs.length&&<p className="muted">Nenhuma exportação neste workspace.</p>}
          {jobs.map(job=><div className="job" key={job.id}>
            <div className="job-line"><strong>{job.title}</strong><span>{job.format.toUpperCase()} · {job.status}</span></div>
            <small>{job.message}</small>
            {(job.status==='na fila'||job.status==='renderizando')&&<><progress value={job.progress} max="100"/><button className="text-button danger" onClick={()=>api('render/cancel',{id:job.id}).then(refreshJobs).catch(alert)}>Cancelar</button></>}
            {job.status==='concluído'&&<a className="text-button accent" href={'/api/download/'+job.id}><Download size={14}/> Baixar arquivo</a>}
            {['falhou','cancelado','interrompido'].includes(job.status)&&<button className="text-button accent" onClick={()=>api('render/retry',{id:job.id}).then(refreshJobs).catch(alert)}>Tentar novamente</button>}
          </div>)}</div>
        </>}
        {dialog==='settings'&&<div className="modal-form diagnostics">
          {diag&&<><p>{diag.os} · {diag.cpu} CPUs lógicas · {(diag.disk/1024**3).toFixed(1)} GiB livres</p>
          {Object.entries(diag.tools).map(([tool,available])=><div key={tool}><strong>{tool}</strong><span>{available?<Check size={14}/>:<Minus size={14}/>} {available?'No PATH':'Ausente no PATH'}</span></div>)}</>}
          <a className="text-button accent" href="/api/backup"><Download size={14}/> Baixar backup do workspace</a>
        </div>}
        {dialog==='history'&&<div className="modal-form diagnostics">
          {history.length===0&&<p className="muted">O projeto ainda não tem versões anteriores.</p>}
          {history.map(revision=><div key={revision.id}><span>{revision.at} UTC</span><button className="text-button accent" onClick={()=>{
            if(!confirm('Restaurar esta revisão do projeto?'))return
            saveQueue.current.then(()=>api<Project>('history/restore',{project:id,id:revision.id})).then(value=>{open(id,value);setDialog(null)}).catch(alert)
          }}>Restaurar</button></div>)}
        </div>}
      </section>
    </div>}
  </div>
}
createRoot(document.getElementById('root')!).render(<App/>)
