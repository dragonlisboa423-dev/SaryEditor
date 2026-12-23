import {useState} from 'react'
import {Clapperboard, Download, Film, Pencil, Sparkles} from 'lucide-react'
import {api} from './api'

export type Job = {id:string; title:string; format:string; status:string; progress:number; message:string}
export type VideoRequest = {prompt:string; seconds:number; model:string; sound:boolean}

const examples = [
  ['Recife', 'Um peixe-palhaço nadando entre os corais de um recife.'],
  ['Floresta', 'Uma aranha subindo em uma árvore, com um passarinho observando.'],
  ['Espaço', 'Um cenário no espaço com estrelas e câmera em órbita.'],
]

type Props = {
  prompt:string; onPrompt:(value:string)=>void
  jobs:Job[]; selected?:Job; onSelect:(id:string)=>void
  onGenerate:(request:VideoRequest)=>Promise<void>
  onCancel:(id:string)=>void; onOpen:(id:string)=>void; busy:boolean
}

export function GenerationStudio({prompt,onPrompt,jobs,selected,onSelect,onGenerate,onCancel,onOpen,busy}:Props) {
  const [duration,setDuration]=useState(5)
  const [sound,setSound]=useState(true)
  const [model,setModel]=useState('')
  const [models,setModels]=useState<string[]>([])
  const [detecting,setDetecting]=useState(false)
  const [modelMessage,setModelMessage]=useState('')
  const video=selected?.status==='concluído'?selected:undefined
  const active=selected?.status==='na fila'||selected?.status==='renderizando'

  async function findModels(){
    setDetecting(true)
    try {
      const installed=await api<string[]>('models')
      setModels(installed)
      if(!installed.includes(model))setModel('')
      setModelMessage(installed.length?'':'Nenhum modelo local instalado no Ollama.')
    } catch {
      setModels([])
      setModel('')
      setModelMessage('Inicie o Ollama no mesmo ambiente para criar objetos que ainda não estão no acervo.')
    } finally {setDetecting(false)}
  }

  return <main className="generation" aria-label="Geração de vídeo">
    <div className="generation-wrap">
      <div className="generation-title">
        <Clapperboard size={27} strokeWidth={1.7}/>
        <div><h1>Gere um vídeo</h1><p>Descreva a cena, a ação e os objetos que devem aparecer.</p></div>
      </div>
      <div className="generation-grid">
        <form className="generation-panel form" onSubmit={event=>{
          event.preventDefault()
          void onGenerate({prompt:prompt.trim(),seconds:duration,model,sound})
        }}>
          <label className="generation-label">Descrição do vídeo
            <textarea value={prompt} maxLength={12000} rows={6} onChange={event=>onPrompt(event.target.value)}
              placeholder="Ex.: um peixe-palhaço nada entre corais enquanto a câmera se aproxima."/>
          </label>
          <div className="generation-examples" aria-label="Exemplos de descrição">
            {examples.map(([name,example])=><button type="button" key={name} onClick={()=>onPrompt(example)}>{name}</button>)}
          </div>
          <div className="generation-fields">
            <label>Duração<select aria-label="Duração" value={duration} onChange={event=>setDuration(Number(event.target.value))}>
              {[4,5,6,8].map(seconds=><option key={seconds} value={seconds}>{seconds} s</option>)}
            </select></label>
            <label>Agente local<select aria-label="Agente local" value={model} onChange={event=>setModel(event.target.value)}>
              <option value="">Automático</option>
              {models.map(name=><option key={name} value={name}>{name}</option>)}
            </select></label>
          </div>
          <button className="text-button generation-detect" type="button" disabled={detecting} onClick={findModels}>
            {detecting?'Buscando modelos…':'Buscar modelos no Ollama'}
          </button>
          {modelMessage&&<p className="muted" role="status">{modelMessage}</p>}
          <label className="check"><input type="checkbox" checked={sound} onChange={event=>setSound(event.target.checked)}/>
            Incluir narração quando disponível
          </label>
          <button className="primary generation-submit" disabled={busy||!prompt.trim()}>
            <Sparkles size={17}/> {busy?'Adicionando à fila…':'Gerar vídeo'}
          </button>
        </form>

        <section className="generation-result" aria-label="Resultado da geração">
          <div className="generation-result-title">
            <div><Film size={16}/><h2>{video?.title||'Prévia'}</h2></div>
            <span>{video?'MP4':'Exemplo gerado no SaryEditor'}</span>
          </div>
          <video key={video?.id||'example'} controls playsInline preload="metadata"
            aria-label={video?.title||'Exemplo de vídeo gerado'}
            src={video?'/api/generated-video/'+video.id:'/api/generate/demo'}
            poster={video?undefined:'/api/generate/poster'}/>
          {selected&&<div className="generation-status" role="status">
            {active&&<progress aria-label="Progresso da geração" max={100} value={selected.progress}/>}
            <span>{selected.message}</span>
            {active&&<button className="text-button danger" onClick={()=>onCancel(selected.id)}>Cancelar</button>}
          </div>}
          {video&&<div className="generation-actions">
            <a className="primary resource-download" href={'/api/download/'+video.id}><Download size={15}/> Baixar MP4</a>
            <button className="secondary" onClick={()=>onOpen(video.id)}><Pencil size={15}/> Abrir na edição</button>
          </div>}
        </section>
      </div>
      {jobs.length>0&&<section className="generation-history" aria-label="Histórico de geração">
        <h2>Seus vídeos</h2>
        <div>{jobs.slice(0,16).map(job=><button key={job.id} className="generation-job"
          aria-pressed={selected?.id===job.id} onClick={()=>onSelect(job.id)}>
          <Film size={16}/><strong>{job.title}</strong><small>{job.status}</small>
        </button>)}</div>
      </section>}
    </div>
  </main>
}
