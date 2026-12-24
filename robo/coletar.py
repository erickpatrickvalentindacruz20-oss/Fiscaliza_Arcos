#!/usr/bin/env python3
"""
Robô coletor de dados públicos do SAPL (Sistema de Apoio ao Processo Legislativo)
para o projeto Fiscaliza Arcos.

Lê somente endpoints públicos e oficiais do SAPL (API REST v1/v2).
Respeita pausa entre requisições para não sobrecarregar o servidor da Câmara.
"""

import json
import os
import re
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin

import requests

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "cidade.json"
OUT_PATH = ROOT / "site" / "dados.json"

USER_AGENT = "FiscalizaArcos/1.0 (Transparencia Cidada; dados publicos SAPL)"

# Bairros e localidades conhecidas de Arcos-MG para facilitar a busca
BAIRROS_ARCOS = [
    "Centro", "Calcita", "São Vicente", "Santo Antônio", "São José",
    "Olaria", "Sol Nascente", "Nossa Senhora do Carmo", "Brasília",
    "Jardim Bela Vista", "Bela Vista", "Floresta", "Esplanada",
    "Nova Morada", "Vila Boa Vista", "Boa Vista", "Vila São Pedro",
    "Distrito Industrial", "Jardim Alvorada", "Alvorada", "Santa Efigênia",
    "São Judas", "Niterói", "Jardim Esplanada", "Juca", "Ilha",
    "Paredes", "Córrego das Almas", "Cazanga", "Calciolândia", "Bom Jardim",
    "Vargem Grande", "Jardim Itália", "Residencial Jardim", "Morada do Sol",
    "Planalto", "Sion", "Lourdes", "Fátima", "São Francisco",
]


def load_config() -> Dict[str, Any]:
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def make_session() -> requests.Session:
    s = requests.Session()
    s.headers.update({
        "User-Agent": USER_AGENT,
        "Accept": "application/json",
    })
    return s


def api_get_all(
    session: requests.Session,
    base_url: str,
    endpoint: str,
    params: Optional[Dict[str, Any]] = None,
    pause: float = 0.8,
    max_pages: int = 80,
) -> List[Dict[str, Any]]:
    """Percorre todas as páginas de um endpoint paginado do SAPL."""
    url = urljoin(base_url.rstrip("/") + "/", endpoint.lstrip("/"))
    results: List[Dict[str, Any]] = []
    query = dict(params or {})
    query.setdefault("page_size", 100)

    for page_num in range(1, max_pages + 1):
        try:
            resp = session.get(url, params=query if page_num == 1 else None, timeout=30)
            if resp.status_code == 404:
                print(f"[aviso] Endpoint não encontrado (404): {url}")
                break
            resp.raise_for_status()
            data = resp.json()
        except Exception as exc:
            print(f"[erro] Falha ao consultar {url}: {exc}")
            break

        if isinstance(data, list):
            results.extend(data)
            break

        page_items = data.get("results", [])
        results.extend(page_items)
        next_url = data.get("pagination", {}).get("links", {}).get("next") or data.get("next")

        if not next_url or not page_items:
            break

        url = next_url
        if pause > 0:
            time.sleep(pause)

    return results


def normalizar_texto(texto: str) -> str:
    return re.sub(r"\s+", " ", (texto or "").strip())


def classificar_proposta(tipo_sigla: str, tipo_nome: str, ementa: str) -> str:
    """
    Classifica cada proposta em uma das 5 categorias do Radar:
    - homenagens: título de cidadão, moção de aplauso/pesar, nome de rua/praça
    - perguntas_cobrancas: requerimentos de informação, fiscalização, explicações
    - propostas_lei: projetos de lei, resolução, emenda (exceto homenagens)
    - pedidos_bairros: indicações e pedidos de obra/manutenção/serviço nos bairros
    - outros: demais matérias
    """
    t = f"{tipo_sigla} {tipo_nome}".lower()
    e = normalizar_texto(ementa).lower()

    # 1. Homenagens (prioridade para não inflar "propostas de lei")
    padroes_homenagem = [
        "título de cidadão", "titulo de cidadao", "cidadania honorária",
        "moção de aplauso", "mocao de aplauso", "moção de congratula",
        "moção de pesar", "mocao de pesar", "voto de pesar", "voto de louvor",
        "honra ao mérito", "honra ao merito", "medalha", "comenda",
        "diploma", "dá denominação", "da denominacao", "denomina ",
        "passa a denominar", "homenagem", "parabeniza", "datas comemorativas",
    ]
    if "moção" in t or "mocao" in t or any(p in e for p in padroes_homenagem):
        return "homenagens"

    # 2. Perguntas e cobranças (fiscalização oficial)
    padroes_cobranca = [
        "informações", "informacoes", "esclarecimentos", "explicação",
        "explicacao", "cópia", "copia", "contrato", "licitação", "licitacao",
        "prestação de contas", "prestacao de contas", "empenho", "nota fiscal",
        "convocação", "convocacao", "audiência pública", "audiencia publica",
        "fiscalização", "fiscalizacao", "relatório", "relatorio", "cronograma",
        "qual o motivo", "por que", "prazo", "encaminhe a esta casa",
    ]
    if "requerimento" in t and any(p in e for p in padroes_cobranca):
        return "perguntas_cobrancas"
    if "pedido de informação" in t or "pedido de informacao" in t:
        return "perguntas_cobrancas"

    # 3. Pedidos de melhoria nos bairros (indicações e obras/serviços)
    padroes_bairro = [
        "indicação", "indicacao", "tapa-buraco", "tapa buraco", "asfalto",
        "recapeamento", "pavimentação", "pavimentacao", "iluminação",
        "iluminacao", "lâmpada", "lampada", "braço de luz", "poda",
        "capina", "limpeza", "bueiro", "esgoto", "água", "agua",
        "quebra-mola", "redutor de velocidade", "faixa de pedestre",
        "sinalização", "sinalizacao", "semáforo", "semaforo", "trânsito",
        "transito", "praça", "praca", "quadra", "creche", "escola",
        "posto de saúde", "ubs", "calçada", "calcada", "meio-fio",
        "estacionamento", "ônibus", "onibus", "loteamento", "rua ", "avenida ",
    ]
    if "indicação" in t or "indicacao" in t or any(p in e for p in padroes_bairro):
        return "pedidos_bairros"

    # 4. Propostas de lei (excluindo homenagens já filtradas acima)
    if any(k in t for k in ["projeto de lei", "plc", "plo", "lei complementar", "emenda", "projeto de resolução", "projeto de decreto"]):
        return "propostas_lei"

    if "requerimento" in t:
        return "perguntas_cobrancas"

    return "outros"


def extrair_bairros(ementa: str) -> List[str]:
    texto_low = (ementa or "").lower()
    encontrados = []
    for b in BAIRROS_ARCOS:
        if re.search(r"\b" + re.escape(b.lower()) + r"\b", texto_low):
            encontrados.append(b)
    return encontrados


def coletar():
    cfg = load_config()
    sapl = cfg["sapl_url"].rstrip("/")
    pause = float(cfg.get("pausa_entre_requisicoes_seg", 0.8))
    data_inicio = cfg.get("data_inicio_mandato", "2025-01-01")
    ano_inicio = int(data_inicio.split("-")[0])

    print(f"Iniciando coleta no SAPL: {sapl}")
    session = make_session()

    # 1. Legislatura atual
    legislaturas = api_get_all(session, sapl, "/api/parlamentares/legislatura/", pause=pause, max_pages=5)
    leg_atual = None
    for leg in sorted(legislaturas, key=lambda x: x.get("data_inicio", ""), reverse=True):
        di = leg.get("data_inicio") or ""
        df = leg.get("data_fim") or "9999-12-31"
        if di <= data_inicio <= df or di.startswith(str(ano_inicio)):
            leg_atual = leg
            break
    if not leg_atual and legislaturas:
        leg_atual = sorted(legislaturas, key=lambda x: x.get("data_inicio", ""), reverse=True)[0]

    leg_id = leg_atual.get("id") if leg_atual else None
    print(f"Legislatura selecionada: {leg_atual.get('__str__', leg_id) if leg_atual else 'Nenhuma'}")

    # 2. Parlamentares & Mandatos
    parlamentares_raw = api_get_all(session, sapl, "/api/parlamentares/parlamentar/", pause=pause, max_pages=10)
    mandatos_raw = api_get_all(
        session,
        sapl,
        "/api/parlamentares/mandato/",
        params={"legislatura": leg_id} if leg_id else None,
        pause=pause,
        max_pages=5,
    )
    filiacoes_raw = api_get_all(session, sapl, "/api/parlamentares/filiacao/", pause=pause, max_pages=15)
    partidos_raw = api_get_all(session, sapl, "/api/parlamentares/partido/", pause=pause, max_pages=5)

    partidos_map = {p["id"]: p.get("sigla", "") for p in partidos_raw if "id" in p}

    # Última filiação por parlamentar
    filiacao_map: Dict[int, str] = {}
    for fil in sorted(filiacoes_raw, key=lambda x: x.get("data") or "", reverse=False):
        pid = fil.get("parlamentar")
        part_id = fil.get("partido")
        if pid and part_id:
            filiacao_map[pid] = partidos_map.get(part_id, "")

    ativos_ids = set()
    for m in mandatos_raw:
        pid = m.get("parlamentar")
        if pid and m.get("titular", True):
            ativos_ids.add(pid)

    vereadores_map: Dict[int, Dict[str, Any]] = {}
    for p in parlamentares_raw:
        pid = p.get("id")
        if not pid:
            continue
        if ativos_ids and pid not in ativos_ids:
            continue
        if not ativos_ids and not p.get("ativo", False):
            continue

        foto = p.get("fotografia") or ""
        if foto and foto.startswith("/"):
            foto = sapl + foto

        vereadores_map[pid] = {
            "id": pid,
            "nome": p.get("nome_parlamentar") or p.get("nome_completo") or f"Vereador {pid}",
            "nome_completo": p.get("nome_completo") or "",
            "partido": filiacao_map.get(pid, "Sem partido"),
            "foto": foto,
            "email": p.get("email") or "",
            "telefone": p.get("telefone") or cfg.get("telefone_camara", ""),
            "link_oficial": f"{sapl}/parlamentar/{pid}",
            "presencas": 0,
            "ausencias": 0,
            "historico_sessoes": [],
            "contagem": {
                "pedidos_bairros": 0,
                "perguntas_cobrancas": 0,
                "propostas_lei": 0,
                "homenagens": 0,
                "outros": 0,
            },
            "total_propostas": 0,
        }

    print(f"Vereadores ativos mapeados: {len(vereadores_map)}")

    # 3. Sessões Plenárias e Presenças
    sessoes_raw = api_get_all(
        session,
        sapl,
        "/api/sessao/sessaoplenaria/",
        params={"data_inicio__gte": data_inicio},
        pause=pause,
        max_pages=20,
    )
    sessoes_raw = [s for s in sessoes_raw if (s.get("data_inicio") or "") >= data_inicio]
    sessoes_raw.sort(key=lambda x: x.get("data_inicio") or "")

    presencas_raw = api_get_all(session, sapl, "/api/sessao/sessaoplenariapresenca/", pause=pause, max_pages=50)
    if not presencas_raw:
        presencas_raw = api_get_all(session, sapl, "/api/sessao/presencaordemdia/", pause=pause, max_pages=50)

    presencas_por_sessao: Dict[int, set] = {}
    for pr in presencas_raw:
        sid = pr.get("sessao_plenaria")
        pid = pr.get("parlamentar")
        if sid and pid:
            presencas_por_sessao.setdefault(sid, set()).add(pid)

    ultima_sessao_data = None
    for s in sessoes_raw:
        sid = s.get("id")
        data_s = s.get("data_inicio")
        if data_s:
            ultima_sessao_data = data_s
        presentes = presencas_por_sessao.get(sid, set())
        if not presentes:
            continue
        for pid, v in vereadores_map.items():
            presente = pid in presentes
            if presente:
                v["presencas"] += 1
            else:
                v["ausencias"] += 1
            v["historico_sessoes"].append({
                "data": data_s,
                "presente": presente,
                "sessao_id": sid,
            })

    print(f"Sessões plenárias no mandato: {len(sessoes_raw)}")

    # 4. Tipos de Matéria, Autores e Matérias Legislativas
    tipos_raw = api_get_all(session, sapl, "/api/materia/tipomaterialegislativa/", pause=pause, max_pages=5)
    tipos_map = {t["id"]: {"sigla": t.get("sigla", ""), "nome": t.get("descricao", "")} for t in tipos_raw if "id" in t}

    autores_raw = api_get_all(session, sapl, "/api/base/autor/", pause=pause, max_pages=10)
    # Mapeia autor_id -> parlamentar_id quando o autor é um vereador
    autor_to_parl: Dict[int, int] = {}
    for a in autores_raw:
        aid = a.get("id")
        obj_id = a.get("object_id")
        nome_a = (a.get("nome") or "").strip().lower()
        tipo_a = str(a.get("__str__", "")).lower()
        if obj_id and obj_id in vereadores_map:
            autor_to_parl[aid] = obj_id
        else:
            for pid, v in vereadores_map.items():
                if v["nome"].lower() == nome_a or v["nome_completo"].lower() == nome_a:
                    autor_to_parl[aid] = pid
                    break

    autorias_raw = api_get_all(session, sapl, "/api/materia/autoria/", pause=pause, max_pages=60)
    autores_por_materia: Dict[int, List[int]] = {}
    for au in autorias_raw:
        mid = au.get("materia")
        aid = au.get("autor")
        if mid and aid in autor_to_parl:
            autores_por_materia.setdefault(mid, []).append(autor_to_parl[aid])

    materias_raw = api_get_all(
        session,
        sapl,
        "/api/materia/materialegislativa/",
        params={"ano__gte": ano_inicio},
        pause=pause,
        max_pages=60,
    )

    propostas_out: List[Dict[str, Any]] = []
    totais_categoria = {
        "pedidos_bairros": 0,
        "perguntas_cobrancas": 0,
        "propostas_lei": 0,
        "homenagens": 0,
        "outros": 0,
    }

    for m in materias_raw:
        data_ap = m.get("data_apresentacao") or ""
        if data_ap and data_ap < data_inicio:
            continue
        mid = m.get("id")
        tipo_info = tipos_map.get(m.get("tipo"), {"sigla": "", "nome": "Proposta"})
        ementa = normalizar_texto(m.get("ementa") or "")
        parl_ids = list(dict.fromkeys(autores_por_materia.get(mid, [])))

        # Só contabiliza propostas de vereadores no placar dos vereadores
        if not parl_ids:
            continue

        categoria = classificar_proposta(tipo_info["sigla"], tipo_info["nome"], ementa)
        totais_categoria[categoria] += 1

        autores_nomes = [vereadores_map[pid]["nome"] for pid in parl_ids if pid in vereadores_map]
        for pid in parl_ids:
            if pid in vereadores_map:
                vereadores_map[pid]["contagem"][categoria] += 1
                vereadores_map[pid]["total_propostas"] += 1

        link_doc = f"{sapl}/materia/{mid}"
        texto_orig = m.get("texto_original") or ""
        if texto_orig and texto_orig.startswith("/"):
            texto_orig = sapl + texto_orig

        propostas_out.append({
            "id": mid,
            "numero": f"{tipo_info['sigla']} {m.get('numero', '')}/{m.get('ano', '')}".strip(),
            "tipo": tipo_info["nome"],
            "categoria": categoria,
            "data": data_ap,
            "ementa": ementa,
            "autores_ids": parl_ids,
            "autores": autores_nomes,
            "bairros": extrair_bairros(ementa),
            "link_oficial": link_doc,
            "link_pdf": texto_orig,
        })

    propostas_out.sort(key=lambda x: x.get("data") or "", reverse=True)

    # Proteção contra queda brusca de dados (ex.: SAPL fora do ar)
    aceitar_queda = os.environ.get("ACEITAR_QUEDA", "false").lower() == "true"
    if OUT_PATH.exists() and not aceitar_queda:
        try:
            anterior = json.loads(OUT_PATH.read_text(encoding="utf-8"))
            qtd_anterior = len(anterior.get("propostas", []))
            if qtd_anterior >= 20 and len(propostas_out) < qtd_anterior * 0.5:
                print(f"[abortado] Coleta trouxe {len(propostas_out)} propostas contra {qtd_anterior} anteriores. Use aceitar_queda=true se for intencional.")
                sys.exit(1)
        except Exception:
            pass

    br_tz = timezone(timedelta(hours=-3))
    agora = datetime.now(br_tz).strftime("%Y-%m-%d %H:%M")

    vereadores_list = sorted(vereadores_map.values(), key=lambda x: x["nome"])

    payload = {
        "atualizado_em": agora,
        "ultima_sessao": ultima_sessao_data,
        "config": cfg,
        "resumo": {
            "total_vereadores": len(vereadores_list),
            "total_sessoes": len(sessoes_raw),
            "total_propostas": len(propostas_out),
            "categorias": totais_categoria,
        },
        "vereadores": vereadores_list,
        "propostas": propostas_out,
    }

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Sucesso! Gravado {OUT_PATH} com {len(vereadores_list)} vereadores, {len(sessoes_raw)} sessões e {len(propostas_out)} propostas.")


if __name__ == "__main__":
    coletar()
