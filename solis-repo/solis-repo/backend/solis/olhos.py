"""As ferramentas de olhar do Solis, pra qualquer cérebro: olhar_camera ("olha
isso na minha mão") e olhar_tela (a tela agora, ou o que passou nela no último
minuto, pela memória da tela). A imagem vai pro modelo de visão (visao.py) e
volta como texto; a conversa mostra a foto (a etapa `visto`) e, enquanto a
câmera está aberta, "Câmera ligada" (a etapa `camera`).

Quem chama passa o Contexto: onde marcar as etapas (a resposta da vez) e se a
conversa é privada (o cadeado: o modelo de visão do computador)."""
from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from typing import Callable

from . import camera, memoria_tela, tela, visao


def _nada(etapa: str, **dados) -> None:
    pass


@dataclass
class Contexto:
    marcar: Callable[..., None] = _nada
    privado: bool = False
    # As linhas de ordem tiradas do texto de fora (corpo.Corpo.tiradas).
    tiradas: list | None = field(default=None)
    # A conversa e a pasta do projeto (organizar.py: o caminho relativo e o
    # voltar atrás de mover, copiar e apagar).
    conversa: int | None = None
    projeto: str | None = None
    # Quem chamou a ferramenta: é por ele que psia.pode_ler decide o que ela mostra.
    cerebro: str = ''


CAMERA_DESCRICAO = (
    'Olha pela câmera do PC agora e responde a pergunta sobre o que aparece (o que ele está mostrando, segurando ou '
    'apontando, um rótulo, um papel, um objeto). Use quando ele pedir pra você olhar, ver ou ler algo "aqui", "na '
    'minha mão", "isso". pergunta: o que ele quer saber, nas palavras dele.')
TELA_DESCRICAO = (
    'Olha a tela do PC e responde a pergunta sobre o que aparece nela (um erro, uma imagem, um gráfico, um vídeo). '
    'segundos_atras: pra algo que JÁ PASSOU ("agora há pouco", "o que apareceu"), quantos segundos voltar (até 60); '
    'vazio ou 0 é a tela de agora.')


def _cercado(texto: str, de: str, ctx: Contexto) -> str:
    from . import corpo
    return corpo.cercar(texto, de, ctx.tiradas)


async def olhar_camera(args: dict, ctx: Contexto | None = None) -> str:
    ctx = ctx or Contexto()
    if not camera.ligada():
        return 'A câmera está desligada no Solis (Configurações → Olhos). Diga ao usuário que dá pra ligar lá.'
    pergunta = str(args.get('pergunta') or '').strip()
    ctx.marcar('buscando', ferramenta='mcp__solis__olhar_camera', alvo='a câmera')
    ctx.marcar('camera', ligada=True)
    inicio = time.perf_counter()
    try:
        foto = await asyncio.to_thread(camera.fotografar)
    except camera.SemCamera as e:
        return f'Não consegui olhar: {e}.'
    except Exception as e:  # noqa: BLE001 — o OpenCV falhou de um jeito que não previ: o cérebro fica sabendo
        return f'Não consegui olhar pela câmera: {type(e).__name__}.'
    finally:
        ctx.marcar('camera', ligada=False)
    ctx.marcar('visto', de='camera', imagem=visao.miniatura(foto), s=round(time.perf_counter() - inicio, 2))
    try:
        texto, quem = await visao.olhar([foto], pergunta, 'a câmera do PC (o que ele está mostrando)', ctx.privado)
    except visao.NaoViu as e:
        return f'Tirei a foto, mas nenhum modelo de visão respondeu ({e}). Diga isso ao usuário.'
    return _cercado(f'(Visto pela câmera agora, por {quem}.)\n{texto}', 'da câmera', ctx)


def _ha(t: float) -> str:
    s = max(0, round(time.time() - t))
    return 'agora' if s < 3 else f'há {s} s'


async def olhar_tela(args: dict, ctx: Contexto | None = None) -> str:
    ctx = ctx or Contexto()
    pergunta = str(args.get('pergunta') or '').strip()
    try:
        segundos = max(0, min(memoria_tela.JANELA_S, int(float(args.get('segundos_atras') or 0))))
    except (TypeError, ValueError):
        segundos = 0
    if segundos and not memoria_tela.ligada():
        return ('A memória da tela está desligada (Configurações → Olhos): o Solis não guarda o que passou. Diga '
                'isso ao usuário; dá pra olhar a tela de agora.')
    if not (tela.ligada() or memoria_tela.ligada()):
        return ('O Solis não está olhando a tela (Configurações → Olhos → Memória da tela, ou Controle da tela). '
                'Diga ao usuário que dá pra ligar lá.')
    ctx.marcar('buscando', ferramenta='mcp__solis__olhar_tela', alvo='a tela')
    if segundos:
        quadros = memoria_tela.recentes(segundos)
        if not quadros:
            return f'A memória da tela não tem nada dos últimos {segundos} s (estava ligada há pouco, ou nada mudou).'
    else:
        try:
            quadros = await asyncio.to_thread(memoria_tela.agora)
        except Exception as e:  # noqa: BLE001 — a tela bloqueada: o cérebro fica sabendo
            return f'Não consegui ver a tela: {type(e).__name__}.'
        if not quadros:
            return ('A tela agora mostra algo privado (senhas, banco, janela anônima ou algo da lista "proibido" '
                    'do usuário): o Solis não olha.')
    rotulos = [f'Tela {q.monitor}, {_ha(q.ate)} ({tela.nome_do_programa(q.programa, q.titulo)}):' for q in quadros]
    for q in quadros:
        ctx.marcar('visto', de='tela', imagem=visao.miniatura(q.jpg))
    o_que = ('a tela do PC dele' if not segundos else
             f'o que passou na tela do PC dele nos últimos {segundos} s, em ordem de tempo')
    try:
        texto, quem = await visao.olhar([q.jpg for q in quadros], pergunta, o_que, ctx.privado,
                                        rotulos if len(quadros) > 1 or segundos else None)
    except visao.NaoViu as e:
        return f'Vi a tela, mas nenhum modelo de visão respondeu ({e}). Diga isso ao usuário.'
    return _cercado(f'(Visto na tela, por {quem}.)\n{texto}', 'da tela', ctx)
