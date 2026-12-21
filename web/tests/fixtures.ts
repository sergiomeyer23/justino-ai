import type { Resposta } from "@/lib/types";

export const fonte = {
  id: "E1", unit_id: "BR-CF1988:art.5", norm_id: "BR-CF1988", norma: "Constituição Federal (dado de teste)", rotulo: "Art. 5º", tipo: "artigo", esfera: "federal",
  trecho: "Todos são iguais perante a lei.", trecho_truncado: false, avisos: [], link_oficial: null, status: { classe: "vigencia_nao_verificada", rotulo: "Vigência não verificada", gravidade: "neutro" as const, vigencia: null, nivel: "norma", fonte: null, verificado_em: null, observacao: null },
};

export const respostaOk: Resposta = {
  modo: "agente", abstem: false, motivo_abstencao: null, categoria_abstencao: null, resposta: "Todos são iguais perante a lei. [E1] Outra frase [E7].",
  fontes: [fonte], referencias_consultadas: [], avisos: [], limitacoes: ["Não é parecer jurídico."], validacao: { aprovada: true, citacoes_validas: ["E1"], citacoes_invalidas: [], referencias_sem_suporte: [], referencias_so_mencionadas: [], sem_citacao: false, nao_cita_unidade_pedida: false, citacao_sem_apoio_na_evidencia: [], copia_do_exemplo: false },
  modelo: "ollama:teste", latencia_llm_s: 12.3, tempo_s: 12.5, aviso: "experimental", resposta_id: "r1", filtros: { esferas: null },
};
