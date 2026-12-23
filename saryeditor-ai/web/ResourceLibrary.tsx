import {useEffect, useState} from 'react'
import {Archive, Download, Image, Plus, Search} from 'lucide-react'
import {api} from './api'

export type ResourceKind = 'model' | 'texture' | 'hdri'
export type SceneResources = Partial<Record<ResourceKind, string>>
type Provider = 'polyhaven' | 'ambientcg'
type Origin = Provider | 'quaternius' | 'saryeditor' | 'kenney'
type Asset = {
  provider: Origin; identifier: string; kind: ResourceKind; title: string
  tags: string[]; source: string; license: string; license_url: string; thumbnail: string
}
type OnlineAsset = Omit<Asset, 'provider'> & {provider: Provider}
type Variant = {key: string; resolution: string; format: string; size: number; cached?: string}
type LocalAsset = Asset & {id: string; variant: Variant; files: {path: string; size: number}[]}
type Choice = {provider: Provider; identifier: string; variant: string; title: string; label: string}
type Batch = {done: boolean; total: number; results: {identifier: string; id?: string; error?: string}[]}

const providers = {polyhaven: 'Poly Haven', ambientcg: 'ambientCG', quaternius: 'Quaternius', saryeditor: 'SaryEditor', kenney: 'Kenney'}
export const resourceKinds = {model: 'Modelo 3D', texture: 'Textura PBR', hdri: 'Iluminação HDRI'}
const batchLimit = 12
const sizeLabel = (size: number) => size > 0 ? ` · ${(size / 1048576).toFixed(1)} MiB` : ''
const variantLabel = (variant: Variant) => `${variant.resolution} · ${variant.format.toUpperCase()}${sizeLabel(variant.size)}`

function AssetPreview({asset}: {asset: Asset}) {
  const [failed, setFailed] = useState(false)
  return asset.thumbnail && !failed
    ? <img className="resource-thumb" src={asset.thumbnail} alt={asset.title}
        loading="lazy" referrerPolicy="no-referrer" onError={() => setFailed(true)}/>
    : <div className="resource-thumb resource-placeholder" aria-hidden><Image size={22}/></div>
}

function AssetCard({asset, children}: {asset: Asset; children: React.ReactNode}) {
  return <article className="asset resource-card">
    <AssetPreview asset={asset}/>
    <strong>{asset.title}</strong>
    <div className="resource-links">
      {asset.source?<a href={asset.source} target="_blank" rel="noreferrer">{providers[asset.provider]}</a>:<span>{providers[asset.provider]}</span>}
      {asset.license_url?<a href={asset.license_url} target="_blank" rel="noreferrer">{asset.license}</a>:<span>{asset.license}</span>}
    </div>
    {children}
  </article>
}

export function ResourceLibrary({active, attached, onImport, pageLayout=false}: {
  active: boolean; attached?: SceneResources; onImport?: (kind: ResourceKind, id: string) => void; pageLayout?: boolean
}) {
  const [view, setView] = useState<'local' | 'search'>('local')
  const [local, setLocal] = useState<LocalAsset[]>([])
  const [filter, setFilter] = useState('')
  const [provider, setProvider] = useState<Provider>('polyhaven')
  const [kind, setKind] = useState<ResourceKind>('model')
  const [query, setQuery] = useState('')
  const [found, setFound] = useState<OnlineAsset[]>([])
  const [page, setPage] = useState<{provider: Provider; kind: ResourceKind; q: string; offset: number; more: boolean}>()
  const [opened, setOpened] = useState('')
  const [variants, setVariants] = useState<Variant[]>([])
  const [variant, setVariant] = useState('')
  const [choices, setChoices] = useState<Choice[]>([])
  const [job, setJob] = useState('')
  const [batch, setBatch] = useState<Batch>()
  const [working, setWorking] = useState(false)
  const [message, setMessage] = useState('')

  const fail = (error: unknown) => setMessage(error instanceof Error ? error.message : String(error))
  useEffect(() => {
    if (!active) return
    api<LocalAsset[]>('resources').then(setLocal).catch(fail)
  }, [active])

  useEffect(() => {
    if (!job) return
    let cancelled = false
    let timer: ReturnType<typeof setTimeout>
    async function poll() {
      try {
        const current = await api<Batch>('resources/jobs/' + job)
        if (cancelled) return
        setBatch(current)
        if (current.done) {
          setJob('')
          setView('local')
          setLocal(await api<LocalAsset[]>('resources'))
        } else {
          timer = setTimeout(poll, 1000)
        }
      } catch (error) {
        if (!cancelled) {
          fail(error)
          timer = setTimeout(poll, 4000)
        }
      }
    }
    void poll()
    return () => {cancelled = true; clearTimeout(timer)}
  }, [job])

  async function search(more = false) {
    const input = more && page ? {...page, offset: page.offset + 20}
      : {provider, kind, q: query.trim(), offset: 0}
    setWorking(true)
    setMessage('')
    setOpened('')
    if (!more) {setPage(undefined); setFound([])}
    try {
      const params = new URLSearchParams({provider: input.provider, kind: input.kind,
        q: input.q, offset: String(input.offset)})
      const result = await api<{items: OnlineAsset[]; more: boolean}>('resources/search?' + params)
      setFound(previous => more ? [...previous, ...result.items] : result.items)
      setPage({...input, more: result.more})
    } catch (error) {fail(error)}
    finally {setWorking(false)}
  }

  async function open(asset: OnlineAsset) {
    const key = asset.provider + ':' + asset.identifier
    if (opened === key) {setOpened(''); return}
    setOpened(key)
    setVariants([])
    setVariant('')
    setWorking(true)
    setMessage('')
    try {
      const result = await api<{options: Variant[]}>('resources/options',
        {provider: asset.provider, identifier: asset.identifier})
      setVariants(result.options)
      setVariant((result.options.find(item => item.resolution === '2K') || result.options[0])?.key || '')
    } catch (error) {fail(error)}
    finally {setWorking(false)}
  }

  async function downloadBatch() {
    setWorking(true)
    setMessage('')
    try {
      const result = await api<{id: string}>('resources/download', {items: choices})
      setJob(result.id)
      setBatch(undefined)
      setChoices([])
    } catch (error) {fail(error)}
    finally {setWorking(false)}
  }

  const visible = local.filter(item =>
    [item.title, item.provider, resourceKinds[item.kind], ...item.tags].join(' ').toLowerCase().includes(filter.trim().toLowerCase()))
  return <div className={pageLayout?"form resource-page":"dock-content form"} hidden={!active}>
    <div className="tabs resource-tabs">
      <button className={view === 'local' ? 'active' : ''} onClick={() => setView('local')}>No computador</button>
      <button className={view === 'search' ? 'active' : ''} onClick={() => setView('search')}>Buscar online</button>
    </div>
    {message && <p className="resource-error" role="alert">{message}</p>}
    {(job || batch) && <div className="asset" role="status">
      {batch ? `${batch.results.length}/${batch.total} processados` : 'Lote na fila…'}
      {batch?.results.filter(item => item.error).map((item, index) =>
        <p className="resource-error" key={index}>{item.identifier}: {item.error}</p>)}
    </div>}
    {choices.length > 0 && <section className="asset resource-card" aria-label="Lote de download">
      {choices.map((choice, index) => <div className="resource-choice" key={index}>
        <span>{choice.title}<small>{choice.label}</small></span>
        <button className="text-button" onClick={() => setChoices(choices.filter((_, i) => i !== index))}
          aria-label={`Remover ${choice.title} do lote`}>Remover</button>
      </div>)}
      <button className="primary wide" disabled={working || !!job} onClick={downloadBatch}>
        <Download size={15}/> Baixar lote ({choices.length})
      </button>
    </section>}
    {view === 'local' ? <>
      <label>Filtrar biblioteca<input value={filter} onChange={event => setFilter(event.target.value)}/></label>
      {local.length > 0 && <a className="secondary resource-download" href="/api/resources/export" download>
        <Archive size={15}/> Exportar biblioteca ZIP
      </a>}
      {!visible.length && <p className="muted">{local.length ? 'Nenhum recurso encontrado.' : 'Os downloads ficam disponíveis aqui para uso offline.'}</p>}
      <div className="resource-grid">{visible.map(asset => <AssetCard key={asset.id} asset={asset}>
        <small>{resourceKinds[asset.kind]} · {variantLabel(asset.variant)}</small>
        {onImport&&<button className="secondary wide" onClick={() => onImport(asset.kind, asset.id)}
          disabled={!attached || attached[asset.kind] === asset.id}>
          <Plus size={14}/>{attached?.[asset.kind] === asset.id ? 'Na cena' : 'Importar para a cena'}
        </button>}
        <details><summary>Arquivos locais ({asset.files.length})</summary>
          {asset.files.map((file, index) => <a className="resource-file" key={file.path} download
            href={`/api/resources/file/${asset.id}/${index}`}>{file.path}</a>)}
        </details>
        <a href={'/api/resources/export/' + asset.id} download>Baixar pacote ZIP</a>
      </AssetCard>)}</div>
    </> : <>
      <form className="form" onSubmit={event => {event.preventDefault(); void search()}}>
        <label>Origem<select value={provider} onChange={event => setProvider(event.target.value as Provider)}>
          <option value="polyhaven">Poly Haven</option><option value="ambientcg">ambientCG</option>
        </select></label>
        <label>Tipo<select value={kind} onChange={event => setKind(event.target.value as ResourceKind)}>
          {Object.entries(resourceKinds).map(([key, label]) => <option value={key} key={key}>{label}</option>)}
        </select></label>
        <label>Buscar recursos<input value={query} maxLength={100} onChange={event => setQuery(event.target.value)}/></label>
        <button className="secondary wide" disabled={working}><Search size={15}/> Buscar</button>
      </form>
      {working && <p className="muted" role="status">Consultando o provedor…</p>}
      {page && !found.length && <p className="muted">Nenhum recurso encontrado.</p>}
      <div className="resource-grid">{found.map((asset, index) => {
        const key = asset.provider + ':' + asset.identifier
        const chosen = variants.find(item => item.key === variant)
        const queued = choices.some(choice => choice.provider === asset.provider &&
          choice.identifier === asset.identifier && choice.variant === variant)
        return <AssetCard key={key + index} asset={asset}>
          <button className="secondary wide" disabled={working} onClick={() => open(asset)}>
            {opened === key ? 'Ocultar opções' : 'Resoluções e formatos'}
          </button>
          {opened === key && <>
            {!working && !variants.length && <p className="muted">Sem variantes disponíveis.</p>}
            {!!variants.length && <label>Resolução e formato<select value={variant}
              onChange={event => setVariant(event.target.value)}>
              {variants.map(item => <option key={item.key} value={item.key}>
                {variantLabel(item)}{item.cached ? ' · offline' : ''}
              </option>)}
            </select></label>}
            {chosen?.cached ? (onImport?<button className="secondary wide" disabled={!attached}
              onClick={() => onImport(asset.kind, chosen.cached!)}>Importar para a cena</button>:<small>Disponível offline</small>)
            : chosen && <button className="secondary wide" disabled={choices.length >= batchLimit || queued}
                onClick={() => setChoices([...choices, {provider: asset.provider, identifier: asset.identifier,
                  variant: chosen.key, title: asset.title, label: variantLabel(chosen)}])}>
                <Plus size={14}/>{queued ? 'No lote' : 'Adicionar ao lote'}
              </button>}
          </>}
        </AssetCard>
      })}</div>
      {page?.more && <button className="secondary wide" disabled={working} onClick={() => search(true)}>Mais resultados</button>}
    </>}
  </div>
}
