"""O que o Solis faz e do que cada coisa precisa (docs/IDEIAS.md, "Selos de requisito" e "Modo
didático"; 28/12/2026): a tela Ferramentas.

Cada função diz onde roda, quanto custa, o que sai do PC e se funciona agora, olhando o estado
de verdade. Os números de placa são os medidos no notebook dele (docs/ESCOPO.md).
"""
from __future__ import annotations

import logging
import os

log = logging.getLogger('solis.selos')

PC, NUVEM, NET, GRATIS = 'Roda no seu PC', 'IA na nuvem', 'Precisa de internet', 'Grátis'


def _online() -> list[str]:
    from . import cerebros, roteador
    return [c for c in roteador._ordem() if c != 'local' and cerebros.disponivel(c)]


def _com_cerebro(quantos: int = 1, local: bool = False):
    def conferir():
        ha = _online()
        if len(ha) >= quantos or (local and _tem_ollama):
            return None
        return ('Precisa de duas IAs no ar', 'cerebros') if quantos > 1 else ('Nenhuma IA no ar agora', 'cerebros')
    return conferir


_tem_ollama = False


def _chave_groq():
    from . import apis
    return None if apis.tem_chave('groq') else ('Falta a chave da Groq', 'cerebros')


def _voz():
    from . import apis, voz
    return None if apis.tem_chave('groq') or voz.disponivel() else ('Falta a chave da Groq ou o Whisper no PC', 'voz')


def _whatsapp():
    from . import whatsapp
    return None if whatsapp.ligado() else ('Desligado', 'celular')


def _telegram():
    from . import telegram
    return None if telegram.ligado() else ('Desligado', 'celular')


def _ligacao():
    from . import ligacao
    return None if ligacao.ligado() else ('Desligada', 'celular')


def _camera():
    from . import camera
    return None if camera.ligada() else ('Desligada', 'ferramentas')


def _tela():
    from . import tela
    return None if tela.ligada() else ('Desligada', 'ferramentas')


def _navegador():
    from . import navegador
    e = navegador.estado()
    return ('Desligado', 'ferramentas') if e['desligado'] else None if e['escolhido'] else ('Nenhum navegador encontrado', 'ferramentas')


def _terminal():
    return None if os.name == 'nt' else ('Só no Windows', None)


def _documentos():
    from . import documentos
    return None if documentos.estado()['pronto'] else ('Faltam as bibliotecas de documento', 'ferramentas')


# (id, nome, o que faz, ícone, selos, como funciona, a conferência)
CATALOGO = [
    ('conversa', 'Conversa', 'Responder e fazer pelas ferramentas', 'conversa', [NUVEM, 'ou 5,6 GB de vídeo no PC'],
     'O texto vai pra primeira IA da sua ordem que estiver no ar. Se ela falhar, a próxima responde. O que é privado só vai pras que você liberou, '
     'e o qwen3:8b ocupa 5,6 GB da placa. Custa a cota da IA que respondeu: a conta está em Configurações → Cérebros.', _com_cerebro(1, True)),
    ('ouvir', 'Ouvir você', 'Transformar a sua fala em texto', 'microfone', [NUVEM, GRATIS, 'ou 0,5 a 1,2 GB de vídeo no PC'],
     'O áudio vai pra Groq, que transcreve de graça dentro da cota. Sem internet, o Whisper transcreve no PC. O áudio não fica guardado.', _voz),
    ('falar', 'Falar com você', 'Responder em voz alta', 'fala', [NUVEM, 'ou no seu PC'],
     'A voz escolhida em Configurações → Voz fala pela nuvem; a do PC é a reserva. Só o texto da resposta sai daqui.', None),
    ('camera', 'Câmera', 'Olhar o que você mostra, quando você pede', 'visao', [NUVEM, 'ou 6,6 GB de vídeo no PC'],
     'Tira uma foto na hora do pedido e uma IA que enxerga responde. A câmera acende só nesse momento. Se a resposta já leu uma página ou um arquivo de fora, '
     'ela pede a sua aprovação antes: um texto malicioso não liga a câmera sozinho.', _camera),
    ('tela', 'Tela do PC', 'Ver a tela, clicar e digitar por você', 'painel', [PC, 'A IA vê o print'],
     'O Solis tira um print e a IA diz onde clicar. Cada clique mostra um cartão com o alvo marcado. O que está na lista Proibido nem chega a pedir.', _tela),
    ('navegador', 'Navegador', 'Abrir páginas, ler e preencher', 'web', [PC, NET],
     'Uma janela de navegador do Solis, no seu PC. Ler é livre; clicar em algo que muda alguma coisa pede a sua aprovação.', _navegador),
    ('terminal', 'Terminal', 'Rodar comandos no Windows', 'terminal', [PC],
     'Todo comando aparece inteiro num cartão antes de rodar. "Sempre" vale só pra aquele comando exato, naquela conversa.', _terminal),
    ('documentos', 'Documentos', 'Criar e ler Word, Excel, PowerPoint e PDF', 'documento', [PC, GRATIS],
     'A IA escreve o conteúdo e bibliotecas no seu PC montam o arquivo.', _documentos),
    ('memoria', 'Memória e Conhecimento', 'Lembrar de você e achar nos seus arquivos', 'memoria', [PC, GRATIS],
     'Tudo fica num banco de dados do Solis. A busca roda nele. Vão pra IA online só os trechos que têm a ver com a pergunta, e os privados só pras que você liberou.', None),
    ('agenda', 'Agenda, tarefas e finanças', 'Anotar e lembrar', 'agenda', [PC, GRATIS],
     'O básico ("que horas são", "gastei 30 no mercado") sai em código, sem IA: na hora e sem gastar cota. O resto a IA entende e o Solis guarda no PC.', None),
    ('treino', 'Treino', 'Peso, fichas, carga e alimentação, com o Ed', 'treino', [PC, 'A IA monta a ficha e estima calorias'],
     '"Pesei 82,3" é anotado sem IA. As contas (média de 7 dias, ritmo, carga) são do código. As calorias de uma refeição são o chute de uma IA: '
     'servem pra ver a tendência. Tudo fica cifrado no PC, e uma IA online só lê quando você pergunta.', None),
    ('planos', 'Planos', 'Um objetivo com passos, prazo e medida, com a Eva', 'tarefas', [PC, 'A IA propõe os passos'],
     'Cada passo vira uma tarefa com data. O Solis conta o que andou e avisa quando o plano para.', None),
    ('agendadas', 'Tarefas agendadas', 'Fazer sozinho num horário', 'agenda', [NUVEM, 'O PC precisa estar ligado'],
     'No horário, o Solis abre uma conversa e faz o pedido como se fosse você. Gasta a cota da IA todas as vezes.', _com_cerebro()),
    ('automacoes', 'Automações', 'Quando acontecer algo, fazer sozinho', 'refazer', [PC, 'IA só nos passos que pedem', 'O PC precisa estar ligado'],
     'Quem vigia a pasta, a página, os gastos e a agenda é código, a cada 30 segundos, de graça. Avisar, anotar tarefa e mover arquivo também não usam IA. '
     'Um passo "pedir pra IA" gasta como uma pergunta. Se disparar demais num dia, ela se desliga e avisa.', None),
    ('oficina', 'Oficina', 'Criar funções novas pra ele mesmo e testar ideias', 'ferramentas', [PC, 'IA na nuvem', 'Você aprova o código'],
     'Faltou uma função? Peça "cria uma peça que…": o Nexus escreve um programa pequeno, o cartão mostra o código e com o que ele mexe, o Solis testa e instala. '
     'Sem as chaves do Solis por perto. A que só calcula roda livre; a que mexe com arquivo, internet ou programa pede aprovação a cada uso. '
     '"Faz um protótipo do 2" constrói uma novidade do Atlas numa pasta separada.', None),
    ('agentes', 'Agentes', 'Uma equipe que trabalha enquanto você faz outra coisa', 'agentes', [NUVEM],
     'Um agente é a mesma IA com instruções próprias e uma conversa só dele. O Gerente divide a missão e chama os outros: cada um gasta a sua parte de tokens, '
     'então uma missão custa várias conversas.', _com_cerebro()),
    ('conselho', 'Conselho e Arena', 'Várias IAs na mesma pergunta', 'agentes', [NUVEM, 'Duas IAs ou mais'],
     'No Conselho elas propõem, criticam umas às outras e uma resume. Na Arena você vota sem saber qual é qual. A tela mostra quanto deve gastar antes.', _com_cerebro(2)),
    ('caderno', 'Caderno do projeto', 'O que cada IA mudou no seu código', 'nota', [PC, GRATIS],
     'O Solis compara a pasta antes e depois de cada resposta. A próxima IA lê antes de mexer: é isso que deixa uma continuar o trabalho da outra.', None),
    ('raiox', 'Raio-X do projeto', 'Explicar uma pasta de código', 'analisar', [PC, 'A explicação usa a nuvem'],
     'Os números e as ligações são lidos do código, no PC. A explicação em palavras é escrita por uma IA e pode errar.', None),
    ('guardiao', 'Guardião', 'Conferir a segurança antes de publicar', 'cadeado', [PC, GRATIS],
     'Procura chave exposta, banco aberto e porta exposta, sem IA: nada do projeto sai do PC. Não achar nada não é garantia.', None),
    ('legenda', 'Legenda e tradução', 'Legendar o que toca no PC', 'legenda', [NUVEM, GRATIS],
     'O som do PC vai em pedaços pra Groq, que transcreve, e outra IA traduz.', _chave_groq),
    ('whatsapp', 'WhatsApp', 'Mandar mensagem no seu WhatsApp', 'web', ['Passa pela Meta', NET, 'Grátis com o número de teste'],
     'Pela API oficial da Meta, só pro seu número. Os avisos vão sozinhos, e "me manda isso no WhatsApp" funciona com qualquer IA. O que é privado não vai.', _whatsapp),
    ('telegram', 'Telegram', 'Falar com o Solis pelo celular', 'celular', ['Passa pelo Telegram', NET, GRATIS],
     'Um robô só seu: texto, áudio, foto e arquivo, com o PC desligado se o Solis estiver na nuvem. Sem WhatsApp, os avisos vão por ele. O que é privado não vai.', _telegram),
    ('ligacao', 'Ligação', 'Ligar pra você quando é urgente', 'telefone', ['Passa por uma operadora', NET, 'Grátis pelo Telegram, ou paga'],
     'Liga quando algo cai ou dá errado, e quando você pede ("me liga às 7h"). Só fala o recado: não escuta. O que é privado não vai.', _ligacao),
    ('vigia', 'Vigia', 'Avisar quando um site muda ou cai', 'web', [PC, NET, GRATIS],
     'O Solis abre a página de tempos em tempos e compara, sem IA. Com o Solis no PC, só vigia com ele ligado; na nuvem, sempre.', None),
]


async def catalogo() -> list[dict]:
    global _tem_ollama
    from . import ollama
    try:
        _tem_ollama = bool(await ollama.instalados())
    except Exception:  # noqa: BLE001 — fora do ar é resposta, não erro
        _tem_ollama = False
    saida = []
    for id_, nome, faz, icone, selos, como, conferir in CATALOGO:
        falta = None
        try:
            falta = conferir() if conferir else None
        except Exception:  # noqa: BLE001
            log.exception('não consegui conferir %s', id_)
            falta = ('Não consegui conferir agora', None)
        saida.append({'id': id_, 'nome': nome, 'faz': faz, 'icone': icone, 'selos': selos, 'como': como,
                      'pronta': falta is None, 'falta': falta[0] if falta else None, 'onde': falta[1] if falta else None})
    return saida
