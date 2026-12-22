export async function api<T>(route:string, body?:unknown):Promise<T> {
  const result = await fetch('/api/'+route, body===undefined?undefined:{
    method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body),
  })
  if (!result.ok) {
    const error = await result.json().catch(()=>null)
    throw new Error(error?.error || 'Falha ao processar a solicitação.')
  }
  return result.json()
}
