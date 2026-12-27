export type Esfera = "federal" | "estadual" | "municipal" | "tribunal";
export const ESFERAS: { id: Esfera; rotulo: string }[] = [
  { id: "federal", rotulo: "Federal" },
  { id: "estadual", rotulo: "Estadual (PR)" },
  { id: "municipal", rotulo: "Municipal" },
  { id: "tribunal", rotulo: "Tribunais (súmulas)" },
];

export type Gravidade = "critico" | "atencao" | "info" | "neutro";

export interface StatusJuridico {
  classe: string;
  rotulo: string;
  gravidade: Gravidade;
  vigencia: string | null;
  nivel: string | null;
  fonte: string | null;
  verificado_em: string | null;
  observacao: string | null;
}

export interface Fonte {
  id: string | null;
  unit_id: string;
  norm_id: string;
  norma: string;
  rotulo: string;
  tipo: string;
  esfera: string;
  trecho: string;
  trecho_truncado: boolean;
  status: StatusJuridico | null;
  avisos: string[];
  link_oficial: string | null;
  direto?: boolean;
}

export interface Referencia {
  referencia: string;
  presenca: "integral" | "parcial" | "apenas_mencionada" | "ausente" | string;
  norm_ids: string[];
  classe_juridica: string | null;
  observacao: string | null;
  n_mencoes: number;
  mencoes: { unit_id: string; norma_que_cita: string }[];
}

export type CategoriaAbstencao = "apenas_mencionada" | "ausente" | "evidencia_insuficiente" | "pedido_recusado" | "validacao" | "vazia";

export interface Validacao {
  aprovada: boolean;
  citacoes_validas: string[];
  citacoes_invalidas: string[];
  referencias_sem_suporte: string[];
  referencias_so_mencionadas: string[];
  sem_citacao: boolean;
  nao_cita_unidade_pedida: boolean;
  citacao_sem_apoio_na_evidencia: string[];
  copia_do_exemplo: boolean;
}

export interface Resposta {
  modo: "agente" | "trechos";
  abstem: boolean;
  motivo_abstencao: string | null;
  categoria_abstencao: CategoriaAbstencao | null;
  resposta: string | null;
  fontes: Fonte[];
  referencias_consultadas: Referencia[];
  avisos: string[];
  limitacoes: string[];
  validacao: Validacao | null;
  modelo: string | null;
  latencia_llm_s: number | null;
  tempo_s: number;
  aviso: string;
  resposta_id: string;
  filtros: { esferas: Esfera[] | null };
  privacidade?: { externo: boolean; removidos: Record<string, number>; bloqueado: boolean } | null;
}

export interface Busca {
  consulta: string;
  resultados: Fonte[];
  referencias: Referencia[];
  motivo_abstencao: string | null;
  aproximados: boolean;
  filtros: { esferas: Esfera[] | null };
  removidos_por_filtro: number;
  normas_alvo: string[];
  aviso: string;
}

export interface Remissao {
  tipo: string;
  mencao: string;
  destino_unit_id: string | null;
  resolvida: boolean;
  motivo: string | null;
}

export interface Unidade {
  unit_id: string;
  norm_id: string;
  norma: string;
  rotulo: string;
  titulo: string | null;
  trilha?: string[];
  artigo_pai?: { unit_id: string; rotulo: string; texto: string } | null;
  remissoes?: Remissao[];
  vigencia?: {
    estado: "confirmada" | "nao_verificada" | "divergencia_aguardando_revisao" | "revogada" | string;
    urn: string | null;
    versao_texto: string | null;
    fonte: string | null;
    verificado_em: string | null;
    observacao: string | null;
  } | null;
  tipo: string;
  esfera: string;
  texto: string;
  status: StatusJuridico | null;
  avisos: string[];
  link_oficial: string | null;
  baixado_em: string | null;
  anterior: string | null;
  proxima: string | null;
}

export interface Norma {
  norm_id: string;
  titulo: string;
  tipo: string;
  esfera: string;
  numero: string | null;
  data: string | null;
  ementa: string | null;
  link_oficial: string | null;
  baixado_em: string | null;
  status: StatusJuridico | null;
  avisos: string[];
  unidades: { unit_id: string; rotulo: string; tipo: string }[];
  total_unidades: number;
}

export interface StatusApi {
  versao: string;
  aviso: string;
  acervo: {
    normas: number;
    unidades: number;
    por_esfera: Record<string, number>;
    por_classe: Record<string, number> | null;
    por_presenca: Record<string, number> | null;
    baixado_ate: string | null;
  };
  recuperacao: string;
  esferas: Esfera[];
  modelo: { nome: string | null; disponivel: boolean | null; configurado: boolean; externo?: boolean };
  feedback: { gravavel: boolean };
  depuracao: boolean;
  nota_atualidade: string;
}

export interface ErroApi {
  codigo: string;
  mensagem: string;
}
