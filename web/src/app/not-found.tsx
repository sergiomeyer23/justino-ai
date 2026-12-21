import Link from "next/link";

export default function NotFound() {
  return (
    <div>
      <h1>Página ou dispositivo não encontrado</h1>
      <p className="muted">O endereço não existe ou o item não está no acervo.</p>
      <Link className="botao secundario" href="/pesquisa">Pesquisar no acervo</Link>
    </div>
  );
}
