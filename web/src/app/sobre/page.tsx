import type { Metadata } from "next";
import Link from "next/link";
import { publico } from "@/lib/publico";

export const metadata: Metadata = { title: "Sobre e limites" };

export default function Page() {
  const pub = publico();
  return (
    <article style={{ maxWidth: "46rem" }}>
      <h1>Sobre o JUSTINO e seus limites</h1>
      <div className="caixa atencao" role="note">
        <strong>Projeto experimental.</strong> O JUSTINO ainda não foi validado juridicamente. Ele <strong>não substitui um advogado habilitado</strong> e nada aqui é parecer
        jurídico.
      </div>

      {pub && (
        <div className="caixa atencao" role="note">
          <strong>Versão de teste, só com trechos.</strong> Aqui não há IA escrevendo respostas: o JUSTINO só mostra os trechos do acervo que mais combinam com a pergunta, cada um com a
          sua fonte. Vigência consultada em fonte oficial para 20 normas federais (por norma, não artigo por artigo). Súmulas do STJ: situação conforme PDF de 05/12/2025, pode ter mudado. O acesso é por convite, com código.
        </div>
      )}

      <h2>O que é</h2>
      {pub ? (
        <p>Um buscador de leis, súmulas e outras normas de um acervo próprio, que mostra o texto literal dos trechos mais parecidos com sua pergunta, com a fonte de cada um.</p>
      ) : (
      <p>
        Um assistente que roda neste computador e consulta um acervo local de leis, súmulas e outras normas. Ele procura os trechos mais parecidos com sua pergunta e, no modo com IA,
        pede a um modelo de linguagem pequeno que resuma só o que está nesses trechos, com a fonte de cada frase.
      </p>
      )}

      <h2>O que ele não é</h2>
      <ul>
        <li>Não é um advogado nem dá orientação para o seu caso.</li>
        <li>Não garante que a resposta esteja certa, completa ou atual.</li>
        <li>Não consulta a internet nem sites oficiais na hora da pergunta.</li>
      </ul>

      <h2>Como ler uma resposta</h2>
      <ol>
        {pub ? (
          <li>Cada trecho mostrado é o texto literal do acervo, com a norma e o dispositivo. Clique nele para ver a unidade completa. Leia o trecho: ele pode não responder ao seu caso.</li>
        ) : (
          <>
        <li>Cada frase da resposta deve terminar com uma fonte <span className="mono">[E1]</span>. Clique nela para ver o trecho do acervo.</li>
        <li>Leia o trecho. Se a frase não decorre dele, a resposta está errada, mesmo que pareça convincente.</li>
          </>
        )}
        <li>Veja o selo de status de cada fonte (vigência não verificada, alterada, revogada, súmula cancelada…). “Vigência não verificada” é o caso comum: o acervo não confirmou se a norma continua em vigor.</li>
        <li>Abra a fonte oficial, quando houver link, e confirme antes de usar.</li>
      </ol>

      <h2>Quando ele se abstém</h2>
      <p>
        O JUSTINO tenta se abster quando falta base, mas essa proteção pode falhar: no teste feito numa versão anterior, ela falhou em 2 de 12 perguntas sem resposta no acervo. Mostrar um
        trecho não significa que ele responde sua pergunta. Ele se abstém quando a norma citada não está no acervo, quando só aparece citada em outros textos, quando os trechos não cobrem a
        pergunta ou quando a resposta gerada não passa nas verificações automáticas. Essas verificações checam só a forma (a citação existe? a norma citada consta das fontes? a frase tem
        apoio no trecho?). Elas <strong>não medem correção jurídica</strong>.
      </p>

      <h2>Por que não há “nível de confiança”</h2>
      <p>
        Um percentual de confiança passaria a ideia de que a resposta foi medida. Ainda não existe método validado para isso aqui, então o JUSTINO não mostra nenhum.
      </p>

      <h2>Estado da avaliação</h2>
      <ul>
        <li>As medições feitas até agora são estruturais (a fonte foi recuperada? a citação é válida?). Estão em <span className="mono">docs/phase3-report.md</span> e <strong>não são validação jurídica</strong>.</li>
        <li>A avaliação independente, com voluntários e um profissional jurídico, <strong>ainda não foi feita</strong>.</li>
        <li>O acervo <strong>não é declarado atualizado</strong>. A legislação muda; confira a fonte oficial.</li>
        {pub ? (
          <li>Esta versão não usa modelo de linguagem: a busca é por palavras, e pode deixar de achar um trecho relevante ou trazer um trecho parecido, mas errado para o seu caso.</li>
        ) : (
          <li>O modelo de linguagem é pequeno (cerca de 1,5 bilhão de parâmetros) e roda só no processador. Ele erra e é lento.</li>
        )}
      </ul>

      <h2>Privacidade</h2>
      <ul>
        {pub ? (
          <li>A pergunta é enviada pela internet ao servidor do JUSTINO (hospedado em serviços gratuitos) apenas para a busca. O JUSTINO não grava o texto da pergunta e não a envia a nenhuma IA externa.</li>
        ) : (
          <li>Tudo roda neste computador. O acervo e as consultas não são enviados a serviços externos.</li>
        )}
        <li>O histórico fica só no seu navegador (<Link href="/historico">veja e apague</Link>). O servidor não registra o texto das perguntas.</li>
        {pub ? (
          <li>Esta versão não recebe comentários sobre respostas: o servidor gratuito não tem onde guardá-los.</li>
        ) : (
          <li>Comentários sobre respostas ficam gravados só neste computador, e o texto da pergunta só entra se você marcar essa opção.</li>
        )}
        <li>Não digite dados pessoais de terceiros nem documentos sigilosos.</li>
      </ul>

      <p className="muted pequeno">
        Os fundamentos de design e de segurança desta interface seguem resumos de trabalho de livros de UX, design visual e segurança web; os livros em si não foram consultados nesta etapa.
      </p>
    </article>
  );
}
