"""O SQLite do Solis — onde as conversas e as memórias ficam guardadas.

Um arquivo só, na pasta de dados do usuário (no Windows, %APPDATA%\\Solis).
`sqlite3` é da biblioteca padrão: nenhum servidor de banco pra instalar, que é o
que local-first pede.

O esquema base é criado na primeira conexão (CREATE ... IF NOT EXISTS). O que
mudou depois entra por MIGRACOES, guiadas por PRAGMA user_version: um banco que
já existe no notebook não ganha coluna nova com IF NOT EXISTS.
"""
import base64
import binascii
import contextlib
import json
import logging
import os
import re
import sqlite3
import threading
import time
import unicodedata
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from . import cofre, repeticao

log = logging.getLogger('solis.banco')

ESQUEMA = """
CREATE TABLE IF NOT EXISTS conversas (
    id     INTEGER PRIMARY KEY,
    criada TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS mensagens (
    id       INTEGER PRIMARY KEY,
    conversa INTEGER NOT NULL REFERENCES conversas(id) ON DELETE CASCADE,
    papel    TEXT NOT NULL CHECK (papel IN ('pessoa', 'solis')),
    texto    TEXT NOT NULL,
    criada   TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS mensagens_da_conversa ON mensagens (conversa, id);
CREATE TABLE IF NOT EXISTS memorias (
    id       INTEGER PRIMARY KEY,
    texto    TEXT NOT NULL,
    tema     TEXT NOT NULL,
    -- 1 quando a pessoa pediu pra guardar; 0 quando o Solis achou relevante.
    pedido   INTEGER NOT NULL DEFAULT 0,
    -- De onde veio. Apagar a conversa não apaga o que foi aprendido nela.
    conversa INTEGER REFERENCES conversas(id) ON DELETE SET NULL,
    criada   TEXT NOT NULL
);
"""

# Cada item leva o banco da versão i pra i+1. Só se acrescenta no fim; nunca se
# edita uma migração que já rodou na máquina de alguém.
MIGRACOES = [
    # 1 — modo privado e busca por significado.
    """
    -- Privada nunca sai da máquina: só modelo local a vê.
    ALTER TABLE memorias ADD COLUMN privada INTEGER NOT NULL DEFAULT 0;
    -- Embedding de uma memória ou mensagem, em float32. `tipo` diz de qual
    -- tabela é o `ref`; não dá pra ter chave estrangeira pra duas tabelas,
    -- então quem apaga a origem apaga o vetor junto (ver apagar_memoria).
    CREATE TABLE vetores (
        tipo  TEXT NOT NULL CHECK (tipo IN ('memoria', 'mensagem')),
        ref   INTEGER NOT NULL,
        vetor BLOB NOT NULL,
        PRIMARY KEY (tipo, ref)
    );
    """,
    # 2 — memória que muda e conversa longa.
    """
    -- "Saí da Syngenta" não apaga "Trabalha na Syngenta": marca a antiga como
    -- substituída pela nova. Sai do prompt e da tela, mas continua no banco —
    -- se o modelo errou a substituição, nada se perdeu.
    ALTER TABLE memorias ADD COLUMN substituida_por INTEGER REFERENCES memorias(id);
    -- Resumo das mensagens antigas da conversa, até a mensagem `resumo_ate`.
    ALTER TABLE conversas ADD COLUMN resumo TEXT;
    ALTER TABLE conversas ADD COLUMN resumo_ate INTEGER NOT NULL DEFAULT 0;
    """,
    # 3 — cérebros externos e importação.
    """
    -- Mensagem dita em sigilo, ou de onde saiu uma memória privada. Não vai pra
    -- modelo de nuvem, nem como histórico nem como trecho.
    ALTER TABLE mensagens ADD COLUMN privada INTEGER NOT NULL DEFAULT 0;
    -- Quem respondeu: 'local', 'claude', 'codex'. Nulo nas falas da pessoa e nas
    -- respostas de antes desta coluna.
    ALTER TABLE mensagens ADD COLUMN cerebro TEXT;
    -- De onde veio a conversa: 'solis', ou 'chatgpt' e 'claude' quando importada.
    ALTER TABLE conversas ADD COLUMN origem TEXT NOT NULL DEFAULT 'solis';
    ALTER TABLE conversas ADD COLUMN titulo TEXT;
    -- Id da conversa no serviço de origem: importar de novo não duplica.
    ALTER TABLE conversas ADD COLUMN externo TEXT;
    CREATE UNIQUE INDEX conversas_externas ON conversas (externo) WHERE externo IS NOT NULL;
    -- Conversa importada da qual o Solis já tirou as memórias. Extrair de anos
    -- de histórico leva horas; isto deixa parar e continuar de onde parou.
    ALTER TABLE conversas ADD COLUMN aprendida INTEGER NOT NULL DEFAULT 0;
    """,
    # 4 — etapas da resposta.
    """
    -- O que o Solis fez pra chegar na resposta, com o tempo de cada etapa (JSON,
    -- a lista de eventos do stream sem o texto). A tela mostra "5 etapas · 3,2 s"
    -- também nas respostas de antes de reabrir o app.
    ALTER TABLE mensagens ADD COLUMN etapas TEXT;
    """,
    # 5 — busca textual nas memórias.
    """
    -- Índice de texto das memórias pra busca da tela de Memória: sem diferença
    -- de acento ("memoria" acha "memória") e por prefixo. Conteúdo externo: o
    -- texto mora só em `memorias`, e os gatilhos mantêm o índice junto.
    -- ATENÇÃO quando a memória privada for criptografada: este índice guarda o
    -- texto legível, e a privada vai ter que sair dele.
    CREATE VIRTUAL TABLE memorias_fts USING fts5(
        texto, tema, content='memorias', content_rowid='id',
        tokenize='unicode61 remove_diacritics 2'
    );
    CREATE TRIGGER memorias_fts_inclui AFTER INSERT ON memorias BEGIN
        INSERT INTO memorias_fts(rowid, texto, tema) VALUES (new.id, new.texto, new.tema);
    END;
    CREATE TRIGGER memorias_fts_apaga AFTER DELETE ON memorias BEGIN
        INSERT INTO memorias_fts(memorias_fts, rowid, texto, tema) VALUES ('delete', old.id, old.texto, old.tema);
    END;
    CREATE TRIGGER memorias_fts_muda AFTER UPDATE OF texto, tema ON memorias BEGIN
        INSERT INTO memorias_fts(memorias_fts, rowid, texto, tema) VALUES ('delete', old.id, old.texto, old.tema);
        INSERT INTO memorias_fts(rowid, texto, tema) VALUES (new.id, new.texto, new.tema);
    END;
    -- As memórias de antes desta versão entram no índice agora.
    INSERT INTO memorias_fts(memorias_fts) VALUES ('rebuild');
    """,
    # 6 — o índice de busca sem as memórias privadas.
    """
    -- A memória privada passa a ficar criptografada (solis/cofre.py), e o
    -- índice da 5 guardava o texto legível de todas. Ele vira um índice com
    -- conteúdo próprio, só das que não são privadas; as privadas são buscadas
    -- abrindo uma a uma (buscar_memorias), que são poucas.
    DROP TRIGGER memorias_fts_inclui;
    DROP TRIGGER memorias_fts_apaga;
    DROP TRIGGER memorias_fts_muda;
    DROP TABLE memorias_fts;
    CREATE VIRTUAL TABLE memorias_fts USING fts5(texto, tema, tokenize='unicode61 remove_diacritics 2');
    CREATE TRIGGER memorias_fts_inclui AFTER INSERT ON memorias WHEN new.privada = 0 BEGIN
        INSERT INTO memorias_fts(rowid, texto, tema) VALUES (new.id, new.texto, new.tema);
    END;
    CREATE TRIGGER memorias_fts_apaga AFTER DELETE ON memorias BEGIN
        DELETE FROM memorias_fts WHERE rowid = old.id;
    END;
    CREATE TRIGGER memorias_fts_muda AFTER UPDATE OF texto, tema, privada ON memorias BEGIN
        DELETE FROM memorias_fts WHERE rowid = old.id;
        INSERT INTO memorias_fts(rowid, texto, tema) SELECT new.id, new.texto, new.tema WHERE new.privada = 0;
    END;
    INSERT INTO memorias_fts(rowid, texto, tema) SELECT id, texto, tema FROM memorias WHERE privada = 0;
    """,
    # 7 — ajustes escolhidos pela tela (a ordem dos cérebros, por enquanto).
    """
    -- Chave e valor em JSON: cada ajuste novo não pede migração própria. Fica
    -- no banco e não num arquivo à parte porque o banco já é o que se copia
    -- pra levar o Solis pra outra máquina.
    CREATE TABLE ajustes (
        chave TEXT PRIMARY KEY,
        valor TEXT NOT NULL
    );
    """,
    # 8 — Conhecimento: os arquivos que o Matheus entrega pro Solis ler.
    """
    -- Só o texto extraído fica, cortado em trechos; o arquivo original não é
    -- copiado. O hash impede o mesmo arquivo de entrar duas vezes. Fonte
    -- privada tem o nome e os trechos selados pelo cofre e fica fora do
    -- índice de busca, como a memória privada.
    CREATE TABLE documentos (
        id      INTEGER PRIMARY KEY,
        nome    TEXT NOT NULL,
        tipo    TEXT NOT NULL CHECK (tipo IN ('pdf', 'nota')),
        paginas INTEGER,
        bytes   INTEGER NOT NULL,
        hash    TEXT NOT NULL UNIQUE,
        privado INTEGER NOT NULL DEFAULT 0,
        criado  TEXT NOT NULL
    );
    -- O vetor fica no próprio trecho: a tabela vetores só aceita memória e
    -- mensagem (CHECK), e mudar um CHECK no SQLite é recriar a tabela.
    CREATE TABLE trechos (
        id        INTEGER PRIMARY KEY,
        documento INTEGER NOT NULL REFERENCES documentos(id) ON DELETE CASCADE,
        ordem     INTEGER NOT NULL,
        pagina    INTEGER,
        texto     TEXT NOT NULL,
        vetor     BLOB
    );
    CREATE INDEX trechos_do_documento ON trechos (documento, ordem);
    CREATE VIRTUAL TABLE trechos_fts USING fts5(texto, tokenize='unicode61 remove_diacritics 2');
    CREATE TRIGGER trechos_fts_inclui AFTER INSERT ON trechos
    WHEN (SELECT privado FROM documentos WHERE id = new.documento) = 0 BEGIN
        INSERT INTO trechos_fts(rowid, texto) VALUES (new.id, new.texto);
    END;
    CREATE TRIGGER trechos_fts_apaga AFTER DELETE ON trechos BEGIN
        DELETE FROM trechos_fts WHERE rowid = old.id;
    END;
    """,
    # 9 — Conhecimento: página web (tipo 'web' e o endereço).
    """
    -- Mudar o CHECK do tipo no SQLite é recriar a tabela. Os trechos vão
    -- junto (a chave estrangeira aponta pra documentos), com os MESMOS ids:
    -- o índice trechos_fts usa o id como rowid e os vetores estão nos
    -- próprios trechos, então nada precisa ser reindexado. Os gatilhos saem
    -- antes do DROP pra não mexerem no índice no meio da troca.
    CREATE TABLE documentos_9 (
        id      INTEGER PRIMARY KEY,
        nome    TEXT NOT NULL,
        tipo    TEXT NOT NULL CHECK (tipo IN ('pdf', 'nota', 'web')),
        paginas INTEGER,
        bytes   INTEGER NOT NULL,
        hash    TEXT NOT NULL UNIQUE,
        privado INTEGER NOT NULL DEFAULT 0,
        criado  TEXT NOT NULL,
        url     TEXT
    );
    INSERT INTO documentos_9 (id, nome, tipo, paginas, bytes, hash, privado, criado)
        SELECT id, nome, tipo, paginas, bytes, hash, privado, criado FROM documentos;
    CREATE TABLE trechos_9 (
        id        INTEGER PRIMARY KEY,
        documento INTEGER NOT NULL REFERENCES documentos_9(id) ON DELETE CASCADE,
        ordem     INTEGER NOT NULL,
        pagina    INTEGER,
        texto     TEXT NOT NULL,
        vetor     BLOB
    );
    INSERT INTO trechos_9 (id, documento, ordem, pagina, texto, vetor)
        SELECT id, documento, ordem, pagina, texto, vetor FROM trechos;
    DROP TRIGGER trechos_fts_inclui;
    DROP TRIGGER trechos_fts_apaga;
    DROP TABLE trechos;
    DROP TABLE documentos;
    -- O RENAME também reescreve a referência de trechos_9 pra "documentos".
    ALTER TABLE documentos_9 RENAME TO documentos;
    ALTER TABLE trechos_9 RENAME TO trechos;
    CREATE INDEX trechos_do_documento ON trechos (documento, ordem);
    CREATE TRIGGER trechos_fts_inclui AFTER INSERT ON trechos
    WHEN (SELECT privado FROM documentos WHERE id = new.documento) = 0 BEGIN
        INSERT INTO trechos_fts(rowid, texto) VALUES (new.id, new.texto);
    END;
    CREATE TRIGGER trechos_fts_apaga AFTER DELETE ON trechos BEGIN
        DELETE FROM trechos_fts WHERE rowid = old.id;
    END;
    """,
    # 10 — PDF escaneado: as páginas que são só imagem esperam o OCR, que roda em
    # segundo plano (ocr.py). `escaneadas` é quantas eram; `faltam`, as que ainda
    # não foram lidas (JSON); `original`, o PDF em base64 — selado se privado —
    # guardado só enquanto falta página, e apagado quando a última é lida.
    """
    ALTER TABLE documentos ADD COLUMN escaneadas INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE documentos ADD COLUMN faltam TEXT;
    ALTER TABLE documentos ADD COLUMN original TEXT;
    """,
    # 11 — tarefas: criadas pela tela ou tiradas da conversa (memoria.aprender).
    # `prazo` é a data local (AAAA-MM-DD) e `hora` (HH:MM) é opcional: "pagar a
    # luz dia 15" não tem hora, e inventar uma seria mentir. `feita` é quando foi
    # marcada (UTC), NULL enquanto aberta. A privada tem o texto selado.
    """
    CREATE TABLE tarefas (
        id       INTEGER PRIMARY KEY,
        texto    TEXT NOT NULL,
        prazo    TEXT,
        hora     TEXT,
        conversa INTEGER REFERENCES conversas(id) ON DELETE SET NULL,
        privada  INTEGER NOT NULL DEFAULT 0,
        criada   TEXT NOT NULL,
        feita    TEXT
    );
    CREATE INDEX tarefas_por_prazo ON tarefas (feita, prazo);
    """,
    # 12 — compromissos da Agenda: o que tem dia (e quase sempre hora) em que o
    # Matheus vai estar em algum lugar. Diferente da tarefa: não se marca como
    # feito, e tem duração (minutos) e lugar. `hora` NULL é o dia inteiro.
    """
    CREATE TABLE compromissos (
        id       INTEGER PRIMARY KEY,
        titulo   TEXT NOT NULL,
        dia      TEXT NOT NULL,
        hora     TEXT,
        duracao  INTEGER,
        onde     TEXT,
        conversa INTEGER REFERENCES conversas(id) ON DELETE SET NULL,
        privado  INTEGER NOT NULL DEFAULT 0,
        criado   TEXT NOT NULL
    );
    CREATE INDEX compromissos_por_dia ON compromissos (dia, hora);
    """,
    # 13 — os avisos do Windows já mostrados (avisos.py), pela chave: o item e a
    # hora do aviso. É o que impede repetir, inclusive depois de religar.
    """
    CREATE TABLE avisos (
        chave    TEXT PRIMARY KEY,
        mostrado TEXT NOT NULL
    );
    """,
    # 14 — o registro do que o Solis fez no computador (pc.py): cada ferramenta
    # chamada, com o que foi pedido e a primeira linha do resultado.
    """
    CREATE TABLE acoes (
        id         INTEGER PRIMARY KEY,
        quando     TEXT NOT NULL,
        conversa   INTEGER,
        ferramenta TEXT NOT NULL,
        argumentos TEXT NOT NULL,
        resultado  TEXT NOT NULL,
        ok         INTEGER NOT NULL
    );
    CREATE INDEX acoes_quando ON acoes (quando);
    """,
    # 15 — a sessão do Claude (Agent SDK) de cada conversa: a próxima mensagem
    # continua nela, com o que ele já leu e fez (agente.py, docs/PARIDADE.md).
    """
    CREATE TABLE sessoes_claude (
        conversa INTEGER PRIMARY KEY REFERENCES conversas(id) ON DELETE CASCADE,
        sessao   TEXT NOT NULL,
        quando   TEXT NOT NULL
    );
    """,
    # 16 — os arquivos anexados a uma mensagem da pessoa (o arquivo mora na
    # pasta de trabalho, em anexos/; aqui fica onde e o quê).
    """
    CREATE TABLE anexos (
        id       INTEGER PRIMARY KEY,
        mensagem INTEGER NOT NULL REFERENCES mensagens(id) ON DELETE CASCADE,
        nome     TEXT NOT NULL,
        caminho  TEXT NOT NULL,
        tipo     TEXT NOT NULL,
        tamanho  INTEGER NOT NULL
    );
    CREATE INDEX anexos_mensagem ON anexos (mensagem);
    """,
    # 17 — a pasta de projeto em que o Claude trabalha numa conversa, e o modo
    # (pedir aprovação, aceitar edições, planejar antes) — docs/PARIDADE.md.
    """
    CREATE TABLE projetos_conversa (
        conversa INTEGER PRIMARY KEY REFERENCES conversas(id) ON DELETE CASCADE,
        pasta    TEXT,
        modo     TEXT NOT NULL DEFAULT 'pedir',
        quando   TEXT NOT NULL
    );
    """,
    # 18 — os pontos de volta: em cada fala da pessoa, a sessão do Claude e a
    # mensagem dela (o uuid do CLI) — é pra onde o "voltar atrás" leva os
    # arquivos (agente.voltar). Sem chave pra mensagens: editar apaga a fala,
    # e o que o Claude mudou nela ainda tem que poder voltar.
    """
    CREATE TABLE pontos_volta (
        mensagem INTEGER NOT NULL,
        conversa INTEGER NOT NULL REFERENCES conversas(id) ON DELETE CASCADE,
        sessao   TEXT NOT NULL,
        uuid     TEXT NOT NULL,
        pasta    TEXT NOT NULL,
        mudou    INTEGER NOT NULL DEFAULT 0,
        quando   TEXT NOT NULL,
        PRIMARY KEY (mensagem, sessao)
    );
    CREATE INDEX pontos_volta_conversa ON pontos_volta (conversa, mensagem);
    """,
    # 19 — os projetos: nome, instruções, arquivos fixos e, se quiser, uma
    # pasta de código; as conversas dentro dele herdam tudo (docs/PARIDADE.md,
    # decidido pelo Matheus em 13/11/2026: juntar o projeto do claude.ai com a
    # pasta de projeto do Claude Code). A conversa sem projeto continua com a
    # pasta e o modo dela em projetos_conversa.
    """
    CREATE TABLE projetos (
        id         INTEGER PRIMARY KEY,
        nome       TEXT NOT NULL,
        instrucoes TEXT NOT NULL DEFAULT '',
        pasta      TEXT,
        criado     TEXT NOT NULL,
        atualizado TEXT NOT NULL
    );
    CREATE TABLE projeto_arquivos (
        id       INTEGER PRIMARY KEY,
        projeto  INTEGER NOT NULL REFERENCES projetos(id) ON DELETE CASCADE,
        nome     TEXT NOT NULL,
        caminho  TEXT NOT NULL,
        tipo     TEXT NOT NULL,
        tamanho  INTEGER NOT NULL,
        criado   TEXT NOT NULL
    );
    CREATE INDEX projeto_arquivos_projeto ON projeto_arquivos (projeto);
    ALTER TABLE projetos_conversa ADD COLUMN projeto INTEGER REFERENCES projetos(id) ON DELETE SET NULL;
    """,
    # 20 — as tarefas agendadas: um pedido que o Claude faz sozinho num horário
    # (agendadas.py). `proxima` em hora local (sem fuso), como a agenda.
    """
    CREATE TABLE agendadas (
        id              INTEGER PRIMARY KEY,
        nome            TEXT NOT NULL,
        pedido          TEXT NOT NULL,
        frequencia      TEXT NOT NULL,
        hora            TEXT NOT NULL,
        dia_semana      INTEGER,
        data            TEXT,
        ativa           INTEGER NOT NULL DEFAULT 1,
        proxima         TEXT,
        ultima          TEXT,
        ultima_conversa INTEGER REFERENCES conversas(id) ON DELETE SET NULL,
        criada          TEXT NOT NULL
    );
    """,
    # 21 — o registro de uso (IDEIAS.md, princípio 4: a taxa de sucesso por
    # função). Uma linha por vez que uma função rodou: o cérebro que respondeu
    # ou falhou, cada ferramenta. Fica mesmo quando a conversa é apagada (a
    # `mensagem` vira nula): é a história da função, não da conversa. O voto
    # do Matheus (1 ou -1) fica na linha do cérebro que respondeu.
    """
    CREATE TABLE usos (
        id       INTEGER PRIMARY KEY,
        quando   TEXT NOT NULL,
        funcao   TEXT NOT NULL,
        ok       INTEGER NOT NULL,
        mensagem INTEGER REFERENCES mensagens(id) ON DELETE SET NULL,
        detalhe  TEXT,
        voto     INTEGER
    );
    CREATE INDEX usos_quando ON usos (quando);
    CREATE INDEX usos_mensagem ON usos (mensagem);
    """,
    # 22 — o voltar atrás dos outros cérebros (corpo.py, editar.py): o arquivo
    # como estava antes da primeira mudança de cada fala da pessoa (a Groq, o
    # Gemini...). O do Claude é o checkpoint do CLI dele (pontos_volta); este é
    # do próprio Solis. `existia` 0: o arquivo foi criado (voltar apaga).
    # Sem chave pra mensagens, como pontos_volta: editar apaga a fala, e o que
    # mudou nela ainda tem que poder voltar.
    """
    CREATE TABLE copias_volta (
        id       INTEGER PRIMARY KEY,
        conversa INTEGER NOT NULL REFERENCES conversas(id) ON DELETE CASCADE,
        mensagem INTEGER NOT NULL,
        caminho  TEXT NOT NULL,
        existia  INTEGER NOT NULL,
        conteudo BLOB,
        quando   TEXT NOT NULL,
        UNIQUE (conversa, mensagem, caminho)
    );
    CREATE INDEX copias_volta_conversa ON copias_volta (conversa, mensagem);
    """,
    # 23 — as finanças do Assessor (financas.py, 22/11/2026): "gastei 50 no
    # mercado" vira um lançamento. O valor em centavos (sempre positivo; o tipo
    # diz se saiu ou entrou) e a categoria ficam abertos, pra somar o mês; a
    # descrição vai selada pelo cofre (IDEIAS.md: "saúde e finanças numa área
    # protegida"). Apagar é marcar `apagado` (dá pra desfazer).
    """
    CREATE TABLE lancamentos (
        id        INTEGER PRIMARY KEY,
        dia       TEXT NOT NULL,
        centavos  INTEGER NOT NULL,
        tipo      TEXT NOT NULL,
        categoria TEXT NOT NULL,
        descricao TEXT NOT NULL,
        forma     TEXT,
        conversa  INTEGER REFERENCES conversas(id) ON DELETE SET NULL,
        criado    TEXT NOT NULL,
        apagado   TEXT
    );
    CREATE INDEX lancamentos_dia ON lancamentos (dia);
    """,
    # 24 — as personalidades (personalidades.py, 25/11/2026): quem está falando
    # em cada conversa (continua até outra ser chamada), quem respondeu cada
    # mensagem e a área de cada memória (IDEIAS.md: "uma memória única, com uma
    # área por personalidade: todos leem, cada um escreve na sua"). Vazio = o
    # Solis de sempre.
    """
    ALTER TABLE conversas ADD COLUMN personalidade TEXT;
    ALTER TABLE mensagens ADD COLUMN personalidade TEXT;
    ALTER TABLE memorias ADD COLUMN area TEXT;
    """,
    # 25 — juntar o PC e o servidor (juntar.py, 26/11/2026): a identidade de cada
    # linha que já viajou de um Solis pro outro (ou que veio de lá), pra copiar
    # de novo sem duplicar. Numa tabela à parte, sem mexer nas outras; e a linha
    # fica mesmo depois de apagada a original — vira lápide: o que o Matheus
    # apagou aqui não volta de lá. `criada` confere que o id não foi reusado.
    """
    CREATE TABLE IF NOT EXISTS juntados (
        tabela TEXT NOT NULL,
        local  INTEGER NOT NULL,
        uid    TEXT NOT NULL UNIQUE,
        criada TEXT,
        PRIMARY KEY (tabela, local)
    );
    """,
    # 26 — a data como o resto do Solis lê (AAAA-MM-DD). Visto em 02/12/2026: o
    # criar_lembrete de um cérebro de API gravou "01/12/2026" (a ferramenta não
    # conferia), e toda resposta da nuvem caía em "erro no servidor" ao montar o
    # contexto das tarefas. A ferramenta agora confere (corpo._dia_iso); aqui, as
    # que já entraram assim.
    """
    UPDATE tarefas SET prazo = substr(prazo, 7, 4) || '-' || substr(prazo, 4, 2) || '-' || substr(prazo, 1, 2)
     WHERE prazo GLOB '[0-3][0-9]/[01][0-9]/[12][0-9][0-9][0-9]';
    UPDATE compromissos SET dia = substr(dia, 7, 4) || '-' || substr(dia, 4, 2) || '-' || substr(dia, 1, 2)
     WHERE dia GLOB '[0-3][0-9]/[01][0-9]/[12][0-9][0-9][0-9]';
    """,
    # 27 — mover, copiar e apagar arquivos (organizar.py, 02/12/2026), pro voltar
    # atrás: o que cada cérebro fez em cada fala, pra desfazer da última pra
    # primeira. `extra`: as pastas criadas no caminho; no apagar, onde ficou na
    # Lixeira ($R...). Sem chave pra mensagens, como copias_volta.
    """
    CREATE TABLE IF NOT EXISTS operacoes_volta (
        id       INTEGER PRIMARY KEY,
        conversa INTEGER NOT NULL REFERENCES conversas(id) ON DELETE CASCADE,
        mensagem INTEGER NOT NULL,
        tipo     TEXT NOT NULL,
        origem   TEXT NOT NULL,
        destino  TEXT,
        extra    TEXT NOT NULL DEFAULT '{}',
        quando   TEXT NOT NULL
    );
    CREATE INDEX IF NOT EXISTS operacoes_volta_conversa ON operacoes_volta (conversa, mensagem);
    """,
    # 28 — quem usa o Solis (pessoa.py, 27/12/2026): o nome saiu do código e veio
    # pra cá. Um banco que já tem conversa ou memória é de antes de o Solis
    # perguntar o nome, e o único que existia era o do Matheus: fica com o nome
    # dele e com o Atlas (pesquisador.py), que pesquisa pelo perfil dele. O banco
    # novo fica sem nome, e a primeira abertura pergunta.
    """
    INSERT OR IGNORE INTO ajustes (chave, valor)
    SELECT 'pessoa', '{"nome": "Matheus", "artigo": "o"}'
     WHERE EXISTS (SELECT 1 FROM conversas) OR EXISTS (SELECT 1 FROM memorias);
    INSERT OR IGNORE INTO ajustes (chave, valor)
    SELECT 'atlas_ligado', 'true'
     WHERE EXISTS (SELECT 1 FROM conversas) OR EXISTS (SELECT 1 FROM memorias);
    INSERT OR IGNORE INTO ajustes (chave, valor)
    SELECT 'primeira_abertura_feita', 'true'
     WHERE EXISTS (SELECT 1 FROM conversas) OR EXISTS (SELECT 1 FROM memorias);
    """,
    # 29 — o compromisso que se repete (repeticao.py, 28/12/2026): a regra em
    # JSON, o último dia em que vale e os dias pulados ("cancela o treino desta
    # quinta"). O `dia` do compromisso é o primeiro da série.
    """
    CREATE TABLE IF NOT EXISTS repeticoes (
        compromisso INTEGER PRIMARY KEY REFERENCES compromissos(id) ON DELETE CASCADE,
        regra       TEXT NOT NULL,
        ate         TEXT,
        sem         TEXT NOT NULL DEFAULT '[]'
    );
    """,
    # 30 — os agentes (agentes.py, 28/12/2026) e cada vez que um trabalhou. Os
    # cinco primeiros são os do docs/AGENTES.md; ele muda, apaga e cria outros.
    # `de`: a conversa que chamou (o Gerente, ou uma conversa comum).
    """
    CREATE TABLE IF NOT EXISTS agentes (
        id         INTEGER PRIMARY KEY,
        nome       TEXT NOT NULL UNIQUE COLLATE NOCASE,
        cargo      TEXT NOT NULL DEFAULT '',
        instrucoes TEXT NOT NULL,
        cerebro    TEXT,
        chefe      INTEGER NOT NULL DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS vezes (
        id       INTEGER PRIMARY KEY,
        agente   INTEGER NOT NULL REFERENCES agentes(id) ON DELETE CASCADE,
        conversa INTEGER NOT NULL UNIQUE REFERENCES conversas(id) ON DELETE CASCADE,
        de       INTEGER REFERENCES conversas(id) ON DELETE SET NULL,
        inicio   TEXT NOT NULL,
        fim      TEXT,
        estado   TEXT
    );
    CREATE INDEX IF NOT EXISTS vezes_agente ON vezes (agente);
    CREATE TABLE IF NOT EXISTS agendada_agente (
        agendada INTEGER PRIMARY KEY REFERENCES agendadas(id) ON DELETE CASCADE,
        agente   INTEGER NOT NULL REFERENCES agentes(id) ON DELETE CASCADE
    );
    INSERT OR IGNORE INTO agentes (nome, cargo, instrucoes, cerebro, chefe) VALUES
    ('Manager', 'Gerente', 'Você recebe uma missão e entrega o resultado dela. Divida em poucas partes, só as que '
     || 'precisam de alguém, e chame o agente certo pra cada uma, com um pedido completo. O que for simples, faça '
     || 'você. Quando uma parte depende da outra, espere o resultado antes. Se o resultado vai virar decisão ou for '
     || 'publicado, peça ao Revisor pra conferir antes de entregar. No fim, junte tudo num texto só: a resposta '
     || 'primeiro, depois como chegou nela, as fontes e o que ficou em aberto ou em conflito.', NULL, 1),
    ('Atlas', 'Pesquisador', 'Você pesquisa. Busque na internet, abra e leia as fontes antes de citar, e prefira a '
     || 'fonte original (documentação, repositório, página do produto). Pra escolher uma ferramenta, traga até 4 '
     || 'opções, com o que cada uma faz melhor, o que falta nela e o custo por mês, e diga qual usaria. Pra validar '
     || 'uma ideia, comece por: já existe pronto? tem de graça? Cada afirmação importante leva o link. Diga quando as '
     || 'fontes discordam e o que não achou.', NULL, 0),
    ('Nexus', 'Desenvolvedor', 'Você escreve código. Leia o que já existe no projeto antes de mudar e siga o jeito '
     || 'dele. Faça a menor mudança que resolve, rode os testes ou o programa e diga o que rodou e o que saiu. Se não '
     || 'deu pra testar, diga. Nunca apague nem publique nada por conta própria.', 'claude', 0),
    ('Athena', 'Documentadora', 'Você lê documentos e escreve. Num documento, separe o que ele diz do que você '
     || 'conclui, e aponte onde está cada coisa. Ao escrever, comece pelo que o leitor precisa saber, com frases '
     || 'curtas e português simples, sem repetir. Nunca complete com informação que não está no material: diga que '
     || 'falta.', NULL, 0),
    ('Sentinel', 'Revisor', 'Você confere o trabalho dos outros. Tente provar que está errado: refaça as contas, abra '
     || 'as fontes citadas, procure o caso que quebra. Num projeto, procure também chave exposta, dado pessoal, porta '
     || 'aberta e tabela sem proteção. Entregue uma lista curta, do mais grave pro menos, com a prova de cada um. Se '
     || 'está certo, diga o que conferiu e pare; não invente problema.', NULL, 0);
    """,
    # 31 — o consumo (consumo.py, 28/12/2026): uma linha por pedido a um modelo, o
    # último limite que cada serviço disse, e o total acumulado de cada sessão do Claude.
    """
    CREATE TABLE IF NOT EXISTS consumo (
        id       INTEGER PRIMARY KEY,
        quando   TEXT NOT NULL,
        cerebro  TEXT NOT NULL,
        modelo   TEXT NOT NULL,
        funcao   TEXT NOT NULL,
        conversa INTEGER REFERENCES conversas(id) ON DELETE SET NULL,
        agente   INTEGER REFERENCES agentes(id) ON DELETE SET NULL,
        entrada  INTEGER,
        saida    INTEGER,
        cache    INTEGER,
        usd      REAL
    );
    CREATE INDEX IF NOT EXISTS consumo_quando ON consumo (quando);
    CREATE INDEX IF NOT EXISTS consumo_agente ON consumo (agente);
    CREATE TABLE IF NOT EXISTS consumo_limites (
        cerebro TEXT NOT NULL,
        modelo  TEXT NOT NULL,
        quando  TEXT NOT NULL,
        dados   TEXT NOT NULL,
        PRIMARY KEY (cerebro, modelo)
    );
    CREATE TABLE IF NOT EXISTS consumo_sessoes (sessao TEXT PRIMARY KEY, total TEXT NOT NULL);
    """,
    # 32 — as notas laterais (notas.py, 28/12/2026). A linha fica depois de vista:
    # é a chave que impede a mesma observação de voltar.
    """
    CREATE TABLE IF NOT EXISTS notas (
        id     INTEGER PRIMARY KEY,
        chave  TEXT NOT NULL UNIQUE,
        quem   TEXT NOT NULL,
        texto  TEXT NOT NULL,
        criada TEXT NOT NULL,
        vista  TEXT
    );
    """,
    # 33 — o índice de busca esquece de verdade (28/12/2026). No FTS5, apagar uma linha
    # só a marca como apagada: um documento que virava privado, ou uma memória apagada,
    # deixava as palavras legíveis no arquivo até o índice se rearrumar sozinho. O
    # 'optimize' reescreve o índice sem o que já saiu; o 'secure-delete' (SQLite 3.42+)
    # fica gravado no índice, e daí em diante apagar tira na hora.
    """
    INSERT INTO memorias_fts(memorias_fts) VALUES ('optimize');
    INSERT INTO memorias_fts(memorias_fts, rank) VALUES ('secure-delete', 1);
    INSERT INTO trechos_fts(trechos_fts) VALUES ('optimize');
    INSERT INTO trechos_fts(trechos_fts, rank) VALUES ('secure-delete', 1);
    """,
    # 34 — a mesa: o Conselho e a Arena (mesa.py, 28/12/2026).
    """
    CREATE TABLE IF NOT EXISTS mesas (
        id     INTEGER PRIMARY KEY,
        tipo   TEXT NOT NULL,   -- 'conselho' ou 'arena'
        pedido TEXT NOT NULL,
        estado TEXT NOT NULL,   -- 'rodando', 'feito', 'falhou', 'parou'
        dados  TEXT NOT NULL,   -- JSON: as falas de cada um, a síntese, o voto
        criada TEXT NOT NULL
    );
    """,
    # 35 — o caderno do projeto (caderno.py, 28/12/2026). `quando` nulo no fim: uma nota que a
    # IA escreveu e a resposta ainda não fechou. Apagar a conversa leva o que foi dito nela.
    """
    CREATE TABLE IF NOT EXISTS caderno (
        id       INTEGER PRIMARY KEY,
        pasta    TEXT NOT NULL,
        conversa INTEGER,
        cerebro  TEXT NOT NULL DEFAULT '',
        agente   TEXT,
        pedido   TEXT NOT NULL DEFAULT '',
        resumo   TEXT NOT NULL DEFAULT '',
        feito    TEXT NOT NULL DEFAULT '',
        por_que  TEXT NOT NULL DEFAULT '',
        falta    TEXT NOT NULL DEFAULT '',
        estado   TEXT NOT NULL DEFAULT 'aberta',
        arquivos TEXT NOT NULL DEFAULT '[]',
        fora     TEXT NOT NULL DEFAULT '[]',
        quando   TEXT NOT NULL
    );
    CREATE INDEX IF NOT EXISTS caderno_pasta ON caderno (pasta, id);
    CREATE TABLE IF NOT EXISTS caderno_projeto (
        pasta      TEXT PRIMARY KEY,
        plano      TEXT NOT NULL DEFAULT '',
        partes     TEXT NOT NULL DEFAULT '[]',
        atualizado TEXT NOT NULL
    );
    CREATE TRIGGER IF NOT EXISTS caderno_sem_conversa BEFORE DELETE ON conversas BEGIN
        UPDATE caderno SET conversa = NULL, pedido = '', resumo = '' WHERE conversa = OLD.id;
    END;
    """,
    # 36 — o treino do Ed (treino.py, 28/12/2026). `dados` é JSON selado: é dado de saúde.
    """
    CREATE TABLE IF NOT EXISTS treino (
        id      INTEGER PRIMARY KEY,
        tipo    TEXT NOT NULL,   -- 'peso', 'treino', 'comida', 'ficha' ou 'metas'
        dia     TEXT NOT NULL,   -- AAAA-MM-DD
        dados   TEXT NOT NULL,
        criado  TEXT NOT NULL
    );
    CREATE INDEX IF NOT EXISTS treino_tipo_dia ON treino (tipo, dia);
    """,
    # 37 — as automações (automacoes.py, 28/12/2026). `estado`: o que ela já viu, pra só disparar
    # com o que é novo. `diario`: a conversa onde os passos sem IA ficam contados.
    """
    CREATE TABLE IF NOT EXISTS automacoes (
        id      INTEGER PRIMARY KEY,
        nome    TEXT NOT NULL,
        gatilho TEXT NOT NULL,   -- JSON
        passos  TEXT NOT NULL,   -- JSON
        estado  TEXT NOT NULL DEFAULT '{}',
        ativa   INTEGER NOT NULL DEFAULT 1,
        diario  INTEGER REFERENCES conversas(id) ON DELETE SET NULL,
        criada  TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS automacao_vezes (
        id        INTEGER PRIMARY KEY,
        automacao INTEGER NOT NULL REFERENCES automacoes(id) ON DELETE CASCADE,
        o_que     TEXT NOT NULL,
        resultado TEXT NOT NULL,
        ok        INTEGER NOT NULL,
        conversa  INTEGER REFERENCES conversas(id) ON DELETE SET NULL,
        quando    TEXT NOT NULL
    );
    CREATE INDEX IF NOT EXISTS automacao_vezes_de ON automacao_vezes (automacao, id);
    """,
    # 38 — os planos (planos.py, 28/12/2026). Cada passo é uma tarefa. Título e medida selados.
    """
    CREATE TABLE IF NOT EXISTS planos (
        id      INTEGER PRIMARY KEY,
        titulo  TEXT NOT NULL,
        medida  TEXT NOT NULL,
        prazo   TEXT,
        quem    TEXT NOT NULL,
        criado  TEXT NOT NULL,
        fechado TEXT
    );
    CREATE TABLE IF NOT EXISTS plano_passos (
        tarefa INTEGER PRIMARY KEY REFERENCES tarefas(id) ON DELETE CASCADE,
        plano  INTEGER NOT NULL REFERENCES planos(id) ON DELETE CASCADE
    );
    """,
    # 39 — o íntimo (psia.py, 29/12/2026). Sempre junto de privada = 1: quem não conhece a
    # marca trata como privado. Ela só abre a porta da PSIA, no cérebro de confiança.
    """
    ALTER TABLE mensagens ADD COLUMN intima INTEGER NOT NULL DEFAULT 0;
    ALTER TABLE memorias ADD COLUMN intima INTEGER NOT NULL DEFAULT 0;
    """,
    # 40 — o Jarvis era o próprio Solis (personalidades.py, 30/12/2026): o que ele disse
    # e aprendeu passa a ser do Solis, que é o vazio.
    """
    UPDATE conversas SET personalidade = NULL WHERE personalidade = 'jarvis';
    UPDATE mensagens SET personalidade = NULL WHERE personalidade = 'jarvis';
    UPDATE memorias SET area = NULL WHERE area = 'jarvis';
    """,
    # 41 — a quem o agente responde (agentes.py, 31/12/2026): o Solis, a Eva, o Ed ou o Assessor.
    """
    ALTER TABLE agentes ADD COLUMN equipe TEXT NOT NULL DEFAULT 'solis';
    """,
    # 42 — o que a PSIA nota (padroes.py, 31/12/2026). `texto` sempre selado; vazio: ele arrancou a
    # página. `de`: as falas (f12) e memórias (m3) de onde saiu, ou o ritmo (hora:3, dia:6).
    """
    CREATE TABLE IF NOT EXISTS observacoes (
        id     INTEGER PRIMARY KEY,
        texto  TEXT NOT NULL,
        de     TEXT NOT NULL,
        estado TEXT NOT NULL DEFAULT 'novo',
        criada TEXT NOT NULL
    );
    """,
    # 43 — quem faz cada tarefa agendada (31/12/2026): o cérebro e o modelo dele. Vazios: o Solis escolhe.
    """
    ALTER TABLE agendadas ADD COLUMN cerebro TEXT;
    ALTER TABLE agendadas ADD COLUMN modelo TEXT;
    """,
    # 44 — as entregas (entregas.py, 01/01/2027): um trabalho de um projeto, feito numa cópia separada dele, que sobrevive à
    # cota que acaba e ao servidor que cai. `recado`: o que mandar na próxima vez (a correção, o comentário dele).
    # `conferida`: o que a conferência achou (JSON). `corrida`: as que fazem a mesma coisa, e só uma entra.
    """
    CREATE TABLE IF NOT EXISTS projeto_entrega (
        projeto  INTEGER PRIMARY KEY REFERENCES projetos(id) ON DELETE CASCADE,
        objetivo TEXT NOT NULL DEFAULT '',
        preparar TEXT NOT NULL DEFAULT '',
        conferir TEXT NOT NULL DEFAULT ''
    );
    CREATE TABLE IF NOT EXISTS entregas (
        id            INTEGER PRIMARY KEY,
        projeto       INTEGER NOT NULL REFERENCES projetos(id) ON DELETE CASCADE,
        titulo        TEXT NOT NULL,
        pedido        TEXT NOT NULL,
        pronta_quando TEXT NOT NULL DEFAULT '',
        agente        INTEGER REFERENCES agentes(id) ON DELETE SET NULL,
        cerebro       TEXT,
        modelo        TEXT,
        so_ele        INTEGER NOT NULL DEFAULT 0,
        depende       TEXT NOT NULL DEFAULT '[]',
        corrida       TEXT,
        estado        TEXT NOT NULL,
        motivo        TEXT NOT NULL DEFAULT '',
        volta         REAL,
        quedas        INTEGER NOT NULL DEFAULT 0,
        tentativas    INTEGER NOT NULL DEFAULT 0,
        recado        TEXT NOT NULL DEFAULT '',
        conversa      INTEGER REFERENCES conversas(id) ON DELETE SET NULL,
        base          TEXT,
        sub           TEXT NOT NULL DEFAULT '',
        preparada     INTEGER NOT NULL DEFAULT 0,
        feita_por     TEXT,
        conferida     TEXT,
        commit_final  TEXT,
        criada        TEXT NOT NULL,
        atualizada    TEXT NOT NULL
    );
    CREATE INDEX IF NOT EXISTS entregas_projeto ON entregas (projeto, estado);
    CREATE INDEX IF NOT EXISTS entregas_conversa ON entregas (conversa);
    """,
    # 45 — a base de cada um (bases.py): de quem é a fonte ('ed', ou 'a12', o agente 12). Sem dono, é de todos. E os capítulos do
    # livro .epub (JSON com os títulos, selado se privado): nele, a `pagina` do trecho é o número do capítulo.
    """
    CREATE TABLE IF NOT EXISTS capitulos (
        documento INTEGER PRIMARY KEY REFERENCES documentos(id) ON DELETE CASCADE,
        titulos   TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS bases (
        dono      TEXT NOT NULL,
        documento INTEGER NOT NULL REFERENCES documentos(id) ON DELETE CASCADE,
        PRIMARY KEY (dono, documento)
    );
    CREATE INDEX IF NOT EXISTS bases_documento ON bases (documento);
    """,
    # 46 — as provas do Argos (provas.py): cada linha é uma prova de um modelo. A pergunta não é guardada: o tipo e a semente a
    # refazem igual. E o agente dele, na equipe do Solis.
    """
    CREATE TABLE IF NOT EXISTS provas (
        id       INTEGER PRIMARY KEY,
        rodada   INTEGER NOT NULL,
        cerebro  TEXT NOT NULL,
        modelo   TEXT NOT NULL,
        tipo     TEXT NOT NULL,
        semente  INTEGER NOT NULL,
        estado   TEXT NOT NULL DEFAULT 'fila',
        tentou   INTEGER NOT NULL DEFAULT 0,
        quando   TEXT,
        serviu   TEXT,
        resposta TEXT,
        porque   TEXT,
        segundos REAL,
        entrada  INTEGER,
        saida    INTEGER,
        usd      REAL
    );
    CREATE INDEX IF NOT EXISTS provas_estado ON provas (estado, id);
    INSERT OR IGNORE INTO agentes (nome, cargo, instrucoes, cerebro, chefe) VALUES
    ('Argos', 'Avaliador', 'Você compara modelos de IA: o acerto, o tempo e o custo de cada um, por tipo de tarefa. Antes de '
     || 'responder qual é melhor, chame ver_provas; o que ela não mediu, diga que não foi medido, e não complete com fama nem '
     || 'com ranking. Meça de novo (medir_modelos) só quando pedirem. Comece pela resposta: qual usar pra quê. Explique em '
     || 'português simples, um conceito novo por vez, na ordem que ver_provas indica, e confira se ficou claro antes do '
     || 'próximo.', NULL, 0);
    """,
    # 47 — o que ele já corrigiu em cada projeto ou agente e vale sempre (licoes.py), e o agente que só olha (limites.py).
    """
    CREATE TABLE IF NOT EXISTS licoes (
        id      INTEGER PRIMARY KEY,
        projeto INTEGER REFERENCES projetos(id) ON DELETE CASCADE,
        agente  INTEGER REFERENCES agentes(id) ON DELETE CASCADE,
        texto   TEXT NOT NULL,
        entrega INTEGER,
        quando  TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS agentes_que_olham (
        agente INTEGER PRIMARY KEY REFERENCES agentes(id) ON DELETE CASCADE
    );
    """,
    # 48 — cada vez que ele pediu mudança numa entrega (boletim.py): sem nenhuma, ela passou de primeira.
    """
    CREATE TABLE IF NOT EXISTS entregas_voltas (
        id      INTEGER PRIMARY KEY,
        entrega INTEGER NOT NULL REFERENCES entregas(id) ON DELETE CASCADE,
        quando  TEXT NOT NULL
    );
    CREATE INDEX IF NOT EXISTS entregas_voltas_entrega ON entregas_voltas (entrega);
    """,
    # 49 — as ordens permanentes (ordens.py): a tarefa agendada que vira entrega de um projeto, e o fim que cada uma teve ('sozinha', 'nada').
    """
    CREATE TABLE IF NOT EXISTS ordens (
        agendada      INTEGER PRIMARY KEY REFERENCES agendadas(id) ON DELETE CASCADE,
        projeto       INTEGER NOT NULL REFERENCES projetos(id) ON DELETE CASCADE,
        pronta_quando TEXT NOT NULL DEFAULT '',
        so_em         TEXT NOT NULL DEFAULT '',
        sozinha       INTEGER NOT NULL DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS entregas_ordem (
        entrega  INTEGER PRIMARY KEY REFERENCES entregas(id) ON DELETE CASCADE,
        agendada INTEGER REFERENCES ordens(agendada) ON DELETE SET NULL,
        fim      TEXT NOT NULL DEFAULT ''
    );
    CREATE INDEX IF NOT EXISTS entregas_ordem_agendada ON entregas_ordem (agendada);
    """,
    # 50 — o trabalho de um agente no fundo, enquanto não acaba (missoes.py). `volta` nula: está rodando agora.
    """
    CREATE TABLE IF NOT EXISTS missoes (
        conversa INTEGER PRIMARY KEY REFERENCES conversas(id) ON DELETE CASCADE,
        volta    REAL,
        voltas   INTEGER NOT NULL DEFAULT 0,
        motivo   TEXT NOT NULL DEFAULT '',
        extra    TEXT NOT NULL
    );
    """,
]


def caminho_padrao() -> Path:
    if os.environ.get('SOLIS_BANCO'):
        return Path(os.environ['SOLIS_BANCO'])
    if os.name == 'nt' and os.environ.get('APPDATA'):
        return Path(os.environ['APPDATA']) / 'Solis' / 'solis.db'
    return Path.home() / '.local' / 'share' / 'solis' / 'solis.db'


_conexao: sqlite3.Connection | None = None   # a de quem abriu o banco (o esquema e as migrações)
_caminho: Path | None = None
_local = threading.local()                    # a conexão de cada thread (_con)
_geracao = 0                                  # muda a cada usar(): as das threads se refazem


def pasta() -> Path:
    """A pasta do banco em uso (nos testes, a temporária)."""
    return arquivo().parent


def arquivo() -> Path:
    """O arquivo do banco em uso (nos testes, o temporário)."""
    return _caminho or caminho_padrao()


def _abrir_conexao(caminho: Path) -> sqlite3.Connection:
    # check_same_thread=False: quem fecha as de uma geração velha pode ser outra thread.
    # timeout: quem escreve espera a vez (WAL: um escreve, todos leem).
    c = sqlite3.connect(caminho, check_same_thread=False, timeout=30)
    c.row_factory = sqlite3.Row
    c.execute('PRAGMA foreign_keys = ON')
    # O SQLite não apaga o que é sobrescrito: o texto antigo sobra no espaço
    # livre das páginas. Com isto ele é zerado — sem isso, o segredo selado
    # depois de descoberto (ver _limpar_rastros) continuava legível no arquivo.
    c.execute('PRAGMA secure_delete = ON')
    return c


def usar(caminho: Path) -> None:
    """Aponta o banco pra outro arquivo — os testes usam um temporário."""
    global _conexao, _caminho, _geracao
    _caminho = caminho
    _geracao += 1
    if _conexao:
        _conexao.close()
    caminho.parent.mkdir(parents=True, exist_ok=True)
    _conexao = _abrir_conexao(caminho)
    # WAL: o servidor MCP (outro processo) lê o mesmo arquivo enquanto o
    # servidor do Solis escreve, sem um travar o outro (e vale pras conexões
    # de cada thread, abaixo). Fica gravado no arquivo.
    _conexao.execute('PRAGMA journal_mode = WAL')
    _copiar_antes(_conexao, caminho)
    _conexao.executescript(ESQUEMA)
    _migrar(_conexao)
    _selar_o_que_falta(_conexao)
    _local.c, _local.geracao = _conexao, _geracao


COPIA_DIAS = 7  # o que ele apagou não pode seguir vivo numa cópia


def _copiar_antes(c: sqlite3.Connection, caminho: Path) -> None:
    """Uma atualização do Solis muda o formato do banco dele: antes, uma cópia ao lado (`solis.db.antes-v30`), que some em
    COPIA_DIAS. O que é selado continua selado nela. Sem espaço pra copiar, segue: cada migração já é tudo ou nada."""
    for velha in caminho.parent.glob(f'{caminho.name}.antes-v*'):
        with contextlib.suppress(OSError):
            if time.time() - velha.stat().st_mtime > COPIA_DIAS * 86400:
                velha.unlink()
    versao = c.execute('PRAGMA user_version').fetchone()[0]
    copia = caminho.with_name(f'{caminho.name}.antes-v{versao}')
    if not 0 < versao < len(MIGRACOES) or copia.exists():
        return
    parcial = copia.with_name(f'{copia.name}.{os.getpid()}.parcial')
    try:
        with contextlib.closing(sqlite3.connect(parcial)) as destino:
            c.backup(destino)
        os.replace(parcial, copia)
    except (OSError, sqlite3.Error) as e:
        log.warning('sem a cópia do banco antes de atualizar: %s', e)
        with contextlib.suppress(OSError):
            parcial.unlink()


def _migrar(c: sqlite3.Connection) -> None:
    versao = c.execute('PRAGMA user_version').fetchone()[0]
    for numero, sql in enumerate(MIGRACOES[versao:], start=versao + 1):
        # executescript faz COMMIT antes de rodar, então a migração e a versão
        # vão juntas num script só: ou as duas ficam, ou nenhuma.
        c.executescript(f'BEGIN; {sql} PRAGMA user_version = {numero}; COMMIT;')
        if numero == 21:
            _importar_usos(c)


# — o registro de uso ————————————————————————————————————————————————————————
# A queda que não é falha: o cérebro sem ferramenta passa a vez de propósito
# (roteador.py), não quebrou.
_QUEDA_DE_PROPOSITO = 'precisa de ferramenta'


def usos_de(etapas: list[dict]) -> list[tuple[str, bool, str | None]]:
    """O que as etapas de uma resposta dizem de cada função: (função, deu certo, detalhe).
    A ferramenta que o Matheus recusou no cartão volta como erro, mas não é
    falha dela: não conta (visto no histórico real, 17/11/2026)."""
    usos = []
    pedidas: dict[str, str] = {}      # id da aprovação → ferramenta
    recusadas: dict[str, int] = {}    # ferramenta → quantas recusas esperando o erro
    for e in etapas:
        etapa = e.get('etapa')
        if etapa == 'aprovacao' and e.get('id'):
            pedidas[e['id']] = e.get('ferramenta') or ''
        elif etapa == 'aprovacao_resposta' and e.get('aprovado') is False and e.get('id') in pedidas:
            nome = pedidas[e['id']]
            recusadas[nome] = recusadas.get(nome, 0) + 1
        elif etapa == 'ferramenta' and not e.get('ok') and recusadas.get(e.get('ferramenta') or '', 0):
            recusadas[e['ferramenta']] -= 1
        elif etapa == 'queda' and e.get('cerebro') and e.get('motivo') != _QUEDA_DE_PROPOSITO:
            usos.append((f'cerebro:{e["cerebro"]}', False, str(e.get('motivo') or '')[:200] or None))
        elif etapa == 'fim' and e.get('cerebro') and not e.get('parada'):
            usos.append((f'cerebro:{e["cerebro"]}', not e.get('cortada'), 'cortada no meio' if e.get('cortada') else None))
        elif etapa == 'ferramenta' and e.get('ferramenta') and 'ok' in e:
            usos.append((f'ferramenta:{e["ferramenta"]}', bool(e['ok']), None))
    return usos


def _inserir_usos(c: sqlite3.Connection, quando: str, mensagem: int | None, etapas: list[dict]) -> None:
    c.executemany('INSERT INTO usos (quando, funcao, ok, mensagem, detalhe) VALUES (?, ?, ?, ?, ?)',
                  [(quando, f, int(ok), mensagem, d) for f, ok, d in usos_de(etapas)])


def _importar_usos(c: sqlite3.Connection) -> None:
    """Uma vez, quando o registro nasce: o que as respostas guardadas já contam."""
    with c:
        for l in c.execute("SELECT id, criada, etapas FROM mensagens WHERE papel = 'solis' AND etapas IS NOT NULL "
                           'ORDER BY id').fetchall():
            etapas = _etapas(cofre.abrir(l[2]))
            if etapas:
                _inserir_usos(c, l[1], l[0], etapas)


def registrar_usos(mensagem: int | None, etapas: list[dict]) -> None:
    """No fim de cada resposta (ou de cada tentativa sem resposta: as quedas contam)."""
    with _con() as c:
        _inserir_usos(c, _agora(), mensagem, etapas)


def votar(mensagem: int, voto: int | None) -> bool:
    """O voto do Matheus numa resposta (1, -1 ou None pra tirar). False se não é
    uma resposta que um cérebro deu."""
    with _con() as c:
        r = c.execute("UPDATE usos SET voto = ? WHERE mensagem = ? AND funcao LIKE 'cerebro:%' AND ok = 1",
                      (voto, mensagem))
    return r.rowcount > 0


def usos(desde: str) -> list[dict]:
    return [dict(l) for l in _con().execute(
        'SELECT quando, funcao, ok, detalhe, voto FROM usos WHERE quando >= ? ORDER BY id', (desde,))]


def _selar_o_que_falta(c: sqlite3.Connection) -> None:
    """Sela o que é privado e ainda está legível: o que veio de antes do cofre,
    e o que ficou pra trás se o servidor caiu no meio. Roda toda vez que o
    banco abre; o que já está selado é pulado, então custa uma consulta."""
    if not cofre.DISPONIVEL:
        return
    falta = f"NOT LIKE '{cofre.PREFIXO}%'"
    with c:
        for l in c.execute(f'SELECT id, texto FROM memorias WHERE privada = 1 AND texto {falta}').fetchall():
            c.execute('UPDATE memorias SET texto = ? WHERE id = ?', (cofre.selar(l['texto']), l['id']))
        conversas = [l['conversa'] for l in c.execute('SELECT DISTINCT conversa FROM mensagens WHERE privada = 1')]
    for conversa in conversas:
        _selar_conversa(c, conversa)
    _limpar_rastros(c)


def _limpar_rastros(c: sqlite3.Connection) -> None:
    """Passa o -wal pro banco e o esvazia. As versões antigas das páginas — com
    o texto de antes de ser selado — ficam no -wal até ele ser reaproveitado;
    truncar tira de lá. (O que o disco guarda por baixo do arquivo, depois de
    apagado, já é com o Windows.)"""
    c.execute('PRAGMA wal_checkpoint(TRUNCATE)')


def _selar_conversa(c: sqlite3.Connection, conversa: int) -> None:
    """Numa conversa com algo privado, sela o texto das mensagens privadas e
    tudo que pode repetir o segredo: o título, o resumo e as etapas guardadas
    com as respostas (o chip de memória guardada leva o texto dela)."""
    with c:
        for l in c.execute('SELECT id, texto FROM mensagens WHERE conversa = ? AND privada = 1', (conversa,)).fetchall():
            c.execute('UPDATE mensagens SET texto = ? WHERE id = ?', (cofre.selar(l['texto']), l['id']))
        for l in c.execute('SELECT id, etapas FROM mensagens WHERE conversa = ? AND etapas IS NOT NULL', (conversa,)).fetchall():
            c.execute('UPDATE mensagens SET etapas = ? WHERE id = ?', (cofre.selar(l['etapas']), l['id']))
        l = c.execute('SELECT titulo, resumo FROM conversas WHERE id = ?', (conversa,)).fetchone()
        if l:
            c.execute(
                'UPDATE conversas SET titulo = ?, resumo = ? WHERE id = ?',
                (cofre.selar(l['titulo']), cofre.selar(l['resumo']), conversa),
            )


def _con() -> sqlite3.Connection:
    """A conexão desta thread. Era uma só pra todas, e duas threads ao mesmo
    tempo nela quebravam (visto em 20/11/2026: o login de um servidor MCP salvava
    numa thread enquanto a tela listava em outra — "sqlite3.InterfaceError: bad
    parameter or other API misuse"). Cada thread tem a sua, no mesmo arquivo;
    as escritas são todas em `with` (commit no fim), então nenhuma fica aberta."""
    if _conexao is None:
        usar(caminho_padrao())
    c = getattr(_local, 'c', None)
    if c is None or getattr(_local, 'geracao', None) != _geracao:
        if c is not None and c is not _conexao:
            c.close()
        c = _abrir_conexao(_caminho)
        _local.c, _local.geracao = c, _geracao
    return c


def ajuste(chave: str):
    """O valor guardado, ou None se nunca foi escolhido pela tela."""
    l = _con().execute('SELECT valor FROM ajustes WHERE chave = ?', (chave,)).fetchone()
    return json.loads(l['valor']) if l else None


def guardar_ajuste(chave: str, valor) -> None:
    with _con() as c:
        c.execute(
            'INSERT INTO ajustes (chave, valor) VALUES (?, ?) '
            'ON CONFLICT(chave) DO UPDATE SET valor = excluded.valor',
            (chave, json.dumps(valor)),
        )


def apagar_ajuste(chave: str) -> None:
    with _con() as c:
        c.execute('DELETE FROM ajustes WHERE chave = ?', (chave,))


def _agora() -> str:
    # UTC no banco; quem converte pra hora local é o front, que sabe o fuso.
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def nova_conversa(origem: str = 'solis', titulo: str | None = None, externo: str | None = None,
                  criada: str | None = None) -> int:
    with _con() as c:
        return c.execute(
            'INSERT INTO conversas (criada, origem, titulo, externo) VALUES (?, ?, ?, ?)',
            (criada or _agora(), origem, titulo, externo),
        ).lastrowid


def conversa_externa(externo: str) -> int | None:
    linha = _con().execute('SELECT id FROM conversas WHERE externo = ?', (externo,)).fetchone()
    return linha['id'] if linha else None


def ultima_conversa() -> int | None:
    # Conversa importada não é "a última": o app reabre a última do próprio Solis.
    # E "última" é a da mensagem mais recente, não a criada por último: com a
    # lista de conversas dá pra voltar a uma antiga e continuar nela.
    linha = _con().execute(
        "SELECT c.id FROM conversas c WHERE c.origem = 'solis' "
        # Nem a parte que um agente fez pra outra conversa, nem a de uma entrega: são as mesmas que não entram nos Recentes.
        'AND NOT EXISTS (SELECT 1 FROM vezes v WHERE v.conversa = c.id AND v.de IS NOT NULL) '
        'AND NOT EXISTS (SELECT 1 FROM entregas e WHERE e.conversa = c.id) '
        'ORDER BY COALESCE((SELECT MAX(m.id) FROM mensagens m WHERE m.conversa = c.id), 0) DESC, c.id DESC '
        'LIMIT 1'
    ).fetchone()
    return linha['id'] if linha else None


# Título de conversa sem título: a primeira fala, numa linha só, até aqui.
TITULO_MAX = 80


def conversas(busca: str = '', limite: int = 200) -> list[dict]:
    """As conversas do Solis com alguma mensagem, da mais recente pra mais
    antiga — a lista do painel. As importadas ficam de fora: são arquivo, e
    voltam pela busca na memória. `busca` procura no título e no texto das
    mensagens, sem diferença de maiúscula (só nas letras sem acento — é o LIKE
    do SQLite). O que está selado (conversa com algo privado) não é achado
    pelo texto, só pelo título — que também fica selado nessas."""
    filtro, args = '', []
    if busca.strip():
        # "!" escapa os curingas do LIKE: buscar "50%" acha "50%", não tudo.
        padrao = '%' + busca.strip().replace('!', '!!').replace('%', '!%').replace('_', '!_') + '%'
        filtro = (
            "AND (c.titulo LIKE ? ESCAPE '!' OR EXISTS "
            "(SELECT 1 FROM mensagens x WHERE x.conversa = c.id AND x.texto LIKE ? ESCAPE '!'))"
        )
        args = [padrao, padrao]
    linhas = _con().execute(
        'SELECT c.id, c.titulo, MAX(m.criada) AS atualizada, '
        "(SELECT texto FROM mensagens p WHERE p.conversa = c.id AND p.papel = 'pessoa' ORDER BY p.id LIMIT 1) AS primeira, "
        "(SELECT intima FROM mensagens p WHERE p.conversa = c.id AND p.papel = 'pessoa' ORDER BY p.id LIMIT 1) AS intima "
        "FROM conversas c JOIN mensagens m ON m.conversa = c.id WHERE c.origem = 'solis' "
        # A parte que um agente fez pra outra conversa não enche os Recentes: o
        # resultado está na que chamou, e ela abre pela tela Agentes.
        'AND NOT EXISTS (SELECT 1 FROM vezes v WHERE v.conversa = c.id AND v.de IS NOT NULL) '
        # A de uma entrega abre pela tela Projetos.
        'AND NOT EXISTS (SELECT 1 FROM entregas e WHERE e.conversa = c.id) '
        f'{filtro} GROUP BY c.id ORDER BY MAX(m.id) DESC LIMIT ?',
        [*args, limite],
    )
    return [
        {
            'id': l['id'],
            'titulo': _rotulo(l),
            'atualizada': l['atualizada'],
        }
        for l in linhas
    ]


# O título de uma conversa que começou íntima. A barra lateral fica à vista de quem passa: nem o resumo do modelo nem o começo da
# fala podem aparecer ali. Ele pode trocar, como em qualquer conversa.
CONVERSA_INTIMA = 'Conversa com a PSIA'


def _rotulo(l: sqlite3.Row) -> str:
    return cofre.abrir(l['titulo']) or (CONVERSA_INTIMA if l['intima'] else _titulo(cofre.abrir(l['primeira']) or ''))


def _titulo(texto: str) -> str:
    """A primeira fala vira título: numa linha só e cortada no fim de uma
    palavra. As reticências ficam com a tela, que corta pela largura."""
    linha = ' '.join(texto.split())
    if len(linha) <= TITULO_MAX:
        return linha
    return linha[:TITULO_MAX].rsplit(' ', 1)[0]


def primeira_do_solis(conversa: int) -> dict | None:
    """A primeira resposta do Solis numa conversa (a ata de uma reunião guardada
    pela legenda), sem carregar a conversa inteira."""
    l = _con().execute(
        "SELECT texto, privada, criada FROM mensagens WHERE conversa = ? AND papel = 'solis' ORDER BY id LIMIT 1",
        (conversa,),
    ).fetchone()
    return {'texto': cofre.abrir(l['texto']), 'privada': bool(l['privada']), 'criada': l['criada']} if l else None


def mensagem_da_pessoa(conversa: int, mensagem: int) -> bool:
    return _con().execute(
        "SELECT 1 FROM mensagens WHERE id = ? AND conversa = ? AND papel = 'pessoa'", (mensagem, conversa)
    ).fetchone() is not None


def apagar_desde(conversa: int, mensagem: int) -> int:
    """Editar uma mensagem ou refazer a resposta: a conversa volta a antes dela.
    Os vetores das mensagens saem junto; o resumo que já cobria alguma delas é
    jogado fora (refaz quando a conversa crescer de novo). As memórias que
    nasceram delas ficam: são fatos sobre o Matheus, não a conversa."""
    with _con() as c:
        c.execute(
            "DELETE FROM vetores WHERE tipo = 'mensagem' AND ref IN "
            '(SELECT id FROM mensagens WHERE conversa = ? AND id >= ?)',
            (conversa, mensagem),
        )
        apagadas = c.execute('DELETE FROM mensagens WHERE conversa = ? AND id >= ?', (conversa, mensagem)).rowcount
        c.execute('UPDATE conversas SET resumo = NULL, resumo_ate = 0 WHERE id = ? AND resumo_ate >= ?', (conversa, mensagem))
    return apagadas


def existe(conversa: int) -> bool:
    return _con().execute('SELECT 1 FROM conversas WHERE id = ?', (conversa,)).fetchone() is not None


def mensagens(conversa: int, depois_de: int = 0) -> list[dict]:
    linhas = _con().execute(
        'SELECT id, papel, texto, criada, privada, intima, cerebro, personalidade, etapas, '
        "(SELECT voto FROM usos u WHERE u.mensagem = mensagens.id AND u.funcao LIKE 'cerebro:%' AND u.ok = 1 "
        'ORDER BY u.id DESC LIMIT 1) AS voto FROM mensagens '
        'WHERE conversa = ? AND id > ? ORDER BY id',
        (conversa, depois_de),
    ).fetchall()
    anexos: dict[int, list[dict]] = {}
    for a in _con().execute(
        'SELECT a.mensagem, a.nome, a.caminho, a.tipo, a.tamanho FROM anexos a '
        'JOIN mensagens m ON m.id = a.mensagem WHERE m.conversa = ? AND m.id > ? ORDER BY a.id',
        (conversa, depois_de),
    ):
        anexos.setdefault(a['mensagem'], []).append(
            {'nome': a['nome'], 'caminho': a['caminho'], 'tipo': a['tipo'], 'tamanho': a['tamanho']}
        )
    return [
        {
            **dict(l),
            'texto': cofre.abrir(l['texto']),
            'privada': bool(l['privada']),
            'intima': bool(l['intima']),
            'etapas': _etapas(cofre.abrir(l['etapas'])),
            'anexos': anexos.get(l['id'], []),
        }
        for l in linhas
    ]


def guardar_anexos(mensagem: int, anexos: list[dict]) -> None:
    with _con() as c:
        c.executemany(
            'INSERT INTO anexos (mensagem, nome, caminho, tipo, tamanho) VALUES (?, ?, ?, ?, ?)',
            [(mensagem, a['nome'], a['caminho'], a['tipo'], a['tamanho']) for a in anexos],
        )


def _etapas(valor: str | None) -> list[dict] | None:
    if not valor:
        return None
    try:
        return json.loads(valor)
    except json.JSONDecodeError:
        return None  # selado e ilegível neste computador


def completar_mensagem(mensagem: int, extra: str) -> None:
    """Põe mais um pedaço no fim da mensagem, selada ou não como ela estava."""
    with _con() as c:
        l = c.execute('SELECT texto FROM mensagens WHERE id = ?', (mensagem,)).fetchone()
        if l:
            novo = cofre.abrir(l['texto']) + extra
            c.execute('UPDATE mensagens SET texto = ? WHERE id = ?', (cofre.selar(novo) if cofre.selado(l['texto']) else novo, mensagem))


def guardar_etapas(mensagem: int, etapas: list[dict]) -> None:
    valor = json.dumps(etapas, ensure_ascii=False)
    conversa = _con().execute('SELECT conversa FROM mensagens WHERE id = ?', (mensagem,)).fetchone()
    if conversa and tem_privada(conversa['conversa']):
        valor = cofre.selar(valor)
    with _con() as c:
        c.execute('UPDATE mensagens SET etapas = ? WHERE id = ?', (valor, mensagem))


def tem_privada(conversa: int) -> bool:
    return _con().execute(
        'SELECT 1 FROM mensagens WHERE conversa = ? AND privada = 1 LIMIT 1', (conversa,)
    ).fetchone() is not None


def ultima_fala_selada(conversa: int | None) -> bool:
    """A última coisa que ele disse nesta conversa é privada ou íntima."""
    l = conversa is not None and _con().execute(
        "SELECT privada FROM mensagens WHERE conversa = ? AND papel = 'pessoa' ORDER BY id DESC LIMIT 1", (conversa,)).fetchone()
    return bool(l and l['privada'])


def com_quem_agora(desde: str) -> str | None:
    """A personalidade da conversa mais recente, se teve mensagem depois de `desde` (UTC)."""
    l = _con().execute('SELECT c.personalidade FROM mensagens m JOIN conversas c ON c.id = m.conversa '
                       'WHERE m.criada >= ? ORDER BY m.id DESC LIMIT 1', (desde,)).fetchone()
    return l['personalidade'] if l else None


def tem_intima(conversa: int) -> bool:
    return _con().execute(
        'SELECT 1 FROM mensagens WHERE conversa = ? AND intima = 1 LIMIT 1', (conversa,)
    ).fetchone() is not None


def tem_trancada(conversa: int) -> bool:
    """Tem algo privado sem ser íntimo."""
    return _con().execute(
        'SELECT 1 FROM mensagens WHERE conversa = ? AND privada = 1 AND intima = 0 LIMIT 1', (conversa,)
    ).fetchone() is not None


def marcar_privada(mensagem: int, intima: bool = False) -> None:
    """A mensagem e a resposta logo depois dela: o que o Solis respondeu a algo
    dito em sigilo costuma repetir o que foi dito. `intima`: a porta da PSIA continua
    aberta; sem ela, o que era íntimo passa a trancado."""
    with _con() as c:
        c.execute(
            f'UPDATE mensagens SET privada = 1, intima = {int(intima)} WHERE id = ? OR id = ('
            '  SELECT MIN(id) FROM mensagens WHERE id > ? AND conversa = '
            '  (SELECT conversa FROM mensagens WHERE id = ?))',
            (mensagem, mensagem, mensagem),
        )
        conversa = c.execute('SELECT conversa FROM mensagens WHERE id = ?', (mensagem,)).fetchone()
    # O que já foi escrito em claro nesta conversa (o título dado antes do
    # aprendizado descobrir o sigilo, por exemplo) é selado agora.
    if conversa:
        _selar_conversa(_con(), conversa['conversa'])
        _limpar_rastros(_con())


def resumo(conversa: int) -> tuple[str | None, int]:
    """(resumo, id da última mensagem que ele cobre). Sem resumo: (None, 0)."""
    linha = _con().execute('SELECT resumo, resumo_ate FROM conversas WHERE id = ?', (conversa,)).fetchone()
    return (cofre.abrir(linha['resumo']), linha['resumo_ate']) if linha else (None, 0)


def titulo(conversa: int) -> str | None:
    linha = _con().execute('SELECT titulo FROM conversas WHERE id = ?', (conversa,)).fetchone()
    return cofre.abrir(linha['titulo']) if linha else None


def _talvez_selar(conversa: int, texto: str | None) -> str | None:
    """Título e resumo de conversa com algo privado podem repetir o segredo."""
    return cofre.selar(texto) if texto != CONVERSA_INTIMA and tem_privada(conversa) else texto


def guardar_titulo(conversa: int, titulo: str) -> None:
    with _con() as c:
        c.execute('UPDATE conversas SET titulo = ? WHERE id = ?', (_talvez_selar(conversa, titulo), conversa))


def apagar_conversa(conversa: int) -> list[str]:
    """Apaga a conversa: as mensagens (e os vetores delas), a sessão do Claude,
    o projeto e os pontos de volta saem juntos. As memórias que nasceram dela
    ficam — são fatos sobre o Matheus, não a conversa. Devolve os caminhos dos
    anexos, pra a rota apagar do disco."""
    with _con() as c:
        anexos = [l[0] for l in c.execute(
            'SELECT a.caminho FROM anexos a JOIN mensagens m ON m.id = a.mensagem WHERE m.conversa = ?', (conversa,))]
        c.execute("DELETE FROM vetores WHERE tipo = 'mensagem' AND ref IN (SELECT id FROM mensagens WHERE conversa = ?)",
                  (conversa,))
        c.execute('DELETE FROM conversas WHERE id = ?', (conversa,))
    return anexos


def guardar_resumo(conversa: int, texto: str, ate: int) -> None:
    with _con() as c:
        c.execute(
            'UPDATE conversas SET resumo = ?, resumo_ate = ? WHERE id = ?',
            (_talvez_selar(conversa, texto), ate, conversa),
        )


def adicionar(conversa: int, papel: str, texto: str, privada: bool = False, cerebro: str | None = None,
              criada: str | None = None, personalidade: str | None = None, intima: bool = False) -> int:
    """`intima` (psia.py) vale por `privada` também."""
    privada = privada or intima
    with _con() as c:
        return c.execute(
            'INSERT INTO mensagens (conversa, papel, texto, criada, privada, intima, cerebro, personalidade) '
            'VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
            (conversa, papel, cofre.selar(texto) if privada else texto, criada or _agora(), int(privada), int(intima), cerebro,
             personalidade if personalidade and personalidade != 'solis' else None),
        ).lastrowid


def personalidade_da_conversa(conversa: int) -> str | None:
    """Quem está falando na conversa (personalidades.py); None = o Solis."""
    l = _con().execute('SELECT personalidade FROM conversas WHERE id = ?', (conversa,)).fetchone()
    return l['personalidade'] if l else None


def guardar_personalidade(conversa: int, personalidade: str | None) -> None:
    with _con() as c:
        c.execute('UPDATE conversas SET personalidade = ? WHERE id = ?',
                  (personalidade if personalidade and personalidade != 'solis' else None, conversa))


def memorias() -> list[dict]:
    """As que valem — as substituídas ficam de fora. Da mais nova pra mais
    antiga, que é a ordem da tela e a do prompt."""
    linhas = _con().execute(
        'SELECT id, texto, tema, pedido, privada, intima, criada, area FROM memorias '
        'WHERE substituida_por IS NULL ORDER BY id DESC'
    )
    return [_memoria(l) for l in linhas]


def _memoria(l: sqlite3.Row) -> dict:
    return {**dict(l), 'texto': cofre.abrir(l['texto']), 'pedido': bool(l['pedido']), 'privada': bool(l['privada']),
            'intima': bool(l['intima'])}


def _sem_acento(texto: str) -> str:
    return ''.join(c for c in unicodedata.normalize('NFKD', texto.lower()) if not unicodedata.combining(c))


def buscar_memorias(busca: str, limite: int = 200) -> list[dict]:
    """As memórias que valem com todas as palavras da busca, por prefixo e sem
    diferença de acento, da mais ligada à busca pra menos (bm25). Busca sem
    palavra nenhuma devolve todas, como memorias().

    As privadas não estão no índice (estão seladas): são abertas e conferidas
    aqui, com a mesma regra, e vêm depois das do índice."""
    palavras = re.findall(r'\w+', busca)
    if not palavras:
        return memorias()
    # Cada palavra entre aspas (o que o FTS5 lê como operador vira texto) e com
    # * no fim: "synge" acha "Syngenta". Separadas por espaço = todas precisam.
    consulta = ' '.join(f'"{p}"*' for p in palavras)
    linhas = _con().execute(
        'SELECT m.id, m.texto, m.tema, m.pedido, m.privada, m.intima, m.criada, m.area '
        'FROM memorias_fts JOIN memorias m ON m.id = memorias_fts.rowid '
        'WHERE memorias_fts MATCH ? AND m.substituida_por IS NULL '
        'ORDER BY bm25(memorias_fts) LIMIT ?',
        (consulta, limite),
    )
    publicas = [_memoria(l) for l in linhas]
    procuradas = [_sem_acento(p) for p in palavras]
    privadas = []
    for m in (m for m in memorias() if m['privada']):
        tem = re.findall(r'\w+', _sem_acento(f'{m["texto"]} {m["tema"]}'))
        if all(any(t.startswith(p) for t in tem) for p in procuradas):
            privadas.append(m)
    return (publicas + privadas)[:limite]


def adicionar_memoria(
    texto: str, tema: str, pedido: bool, conversa: int | None, privada: bool = False, substitui: int | None = None,
    area: str | None = None, intima: bool = False,
) -> int:
    """`area`: a personalidade que aprendeu (personalidades.py); None = a do Solis.
    `intima` (psia.py) vale por `privada` também."""
    privada = privada or intima
    with _con() as c:
        # "trabalho" quando já existe "Trabalho": o mesmo tema, escrito como já estava.
        chave = _sem_acento(tema)
        tema = next((l['tema'] for l in c.execute('SELECT DISTINCT tema FROM memorias WHERE substituida_por IS NULL')
                     if _sem_acento(l['tema']) == chave), tema)
        nova = c.execute(
            'INSERT INTO memorias (texto, tema, pedido, privada, intima, conversa, criada, area) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
            (cofre.selar(texto) if privada else texto, tema, int(pedido), int(privada), int(intima), conversa, _agora(),
             area if area and area != 'solis' else None),
        ).lastrowid
        if substitui is not None:
            c.execute(
                'UPDATE memorias SET substituida_por = ? WHERE id = ? AND substituida_por IS NULL',
                (nova, substitui),
            )
        return nova


# — o que a PSIA nota (padroes.py) ————————————————————————————————————————————————————
def observacoes() -> list[dict]:
    """Todas, da mais nova pra mais antiga; a arrancada vem sem texto, só com as provas."""
    return [{**dict(l), 'texto': cofre.abrir(l['texto']) if l['texto'] else '', 'de': json.loads(l['de'])}
            for l in _con().execute('SELECT id, texto, de, estado, criada FROM observacoes ORDER BY id DESC')]


def adicionar_observacao(texto: str, de: list[str]) -> int:
    with _con() as c:
        return c.execute('INSERT INTO observacoes (texto, de, criada) VALUES (?, ?, ?)',
                         (cofre.selar(texto), json.dumps(de), _agora())).lastrowid


def mudar_observacao(id_: int, estado: str, texto: str | None = None) -> bool:
    with _con() as c:
        return c.execute("UPDATE observacoes SET estado = ?, texto = COALESCE(?, texto) WHERE id = ? AND texto <> ''",
                         (estado, cofre.selar(texto) if texto else None, id_)).rowcount > 0


def arrancar_observacao(id_: int, sem_rastro: bool = False) -> bool:
    """O texto some do banco e do -wal. `sem_rastro`: nem os números das falas ficam."""
    with _con() as c:
        foi = c.execute('DELETE FROM observacoes WHERE id = ?' if sem_rastro else
                        "UPDATE observacoes SET texto = '', estado = 'arrancado' WHERE id = ? AND texto <> ''", (id_,)).rowcount > 0
    if foi:
        _limpar_rastros(_con())
    return foi


# O que ele mesmo disse: nem o pedido a um agente, nem o que o relógio manda por uma tarefa agendada.
_DELE = ("m.papel = 'pessoa' AND c.origem = 'solis' AND m.conversa NOT IN (SELECT conversa FROM vezes) "
         'AND m.texto NOT IN (SELECT pedido FROM agendadas)')


def falas_dele(desde: str, ids: list[int] | None = None) -> list[dict]:
    """O que ele escreveu desde `desde` (ou só estas mensagens), com o que o Solis usou e respondeu logo depois. Conversa com algo privado não entra."""
    quais = f'AND m.id IN ({",".join("?" * len(ids))}) ' if ids is not None else ''
    return [{**dict(l), 'etapas': _etapas(l['etapas'])} for l in _con().execute(
        'SELECT m.id, m.conversa, m.texto, m.criada, r.etapas, r.texto AS resposta FROM mensagens m JOIN conversas c ON c.id = m.conversa '
        "LEFT JOIN mensagens r ON r.id = (SELECT MIN(id) FROM mensagens x WHERE x.conversa = m.conversa AND x.id > m.id AND x.papel = 'solis') "
        f'WHERE {_DELE} AND m.criada >= ? {quais}AND m.conversa NOT IN (SELECT conversa FROM mensagens WHERE privada = 1) ORDER BY m.id', (desde, *(ids or [])))]


def falas_intimas(limite: int) -> list[dict]:
    """As mais novas, escritas ou ditas por ele (o pedido a um agente não é fala dele)."""
    return [{**dict(l), 'texto': cofre.abrir(l['texto'])} for l in _con().execute(
        f'SELECT m.id, m.texto, m.criada FROM mensagens m JOIN conversas c ON c.id = m.conversa WHERE {_DELE} AND m.intima = 1 '
        'ORDER BY m.id DESC LIMIT ?', (limite,))]


def ultima_fala_intima() -> int:
    return _con().execute('SELECT COALESCE(MAX(id), 0) FROM mensagens WHERE intima = 1').fetchone()[0]


def quantas_intimas(depois_de: int) -> int:
    return _con().execute(f'SELECT COUNT(*) FROM mensagens m JOIN conversas c ON c.id = m.conversa WHERE {_DELE} AND m.intima = 1 AND m.id > ?',
                          (depois_de,)).fetchone()[0]


def quando_ele_fala() -> list[tuple[str, bool]]:
    """(quando, é íntima) de cada fala dele, desde a primeira íntima: antes dela, o Solis não
    marcava, e o que era desabafo contaria como conversa comum."""
    return [(l['criada'], bool(l['intima'])) for l in _con().execute(
        f'SELECT m.criada, m.intima FROM mensagens m JOIN conversas c ON c.id = m.conversa WHERE {_DELE} '
        'AND m.id >= (SELECT MIN(id) FROM mensagens WHERE intima = 1) ORDER BY m.id')]


def ultima_mensagem_em() -> str | None:
    return _con().execute('SELECT MAX(criada) FROM mensagens').fetchone()[0]


def de_onde(chaves: list[str]) -> dict[str, dict]:
    """{chave: {'texto', 'quando'}} do que ainda existe (a memória substituída não vale mais)."""
    achado = {}
    for letra, tabela, vale in (('f', 'mensagens', '1'), ('m', 'memorias', 'substituida_por IS NULL')):
        ids = [int(c[1:]) for c in chaves if c[0] == letra]
        for l in _con().execute(f'SELECT id, texto, criada FROM {tabela} WHERE {vale} AND id IN ({",".join("?" * len(ids))})', ids):
            achado[f'{letra}{l["id"]}'] = {'texto': cofre.abrir(l['texto']), 'quando': l['criada']}
    return achado


# — a rede e o bibliotecário (rede.py) —
def memorias_com_origem() -> list[dict]:
    """As que valem, com a conversa de onde vieram."""
    linhas = _con().execute(
        'SELECT id, texto, tema, pedido, privada, intima, criada, area, conversa FROM memorias '
        'WHERE substituida_por IS NULL ORDER BY id DESC'
    )
    return [_memoria(l) for l in linhas]


def memorias_que_corrigiram() -> set[int]:
    """As que valem e entraram no lugar de outra: o que ele disse valeu mais que o que estava guardado."""
    return {l['id'] for l in _con().execute(
        'SELECT DISTINCT n.id FROM memorias v JOIN memorias n ON n.id = v.substituida_por WHERE n.substituida_por IS NULL')}


def titulos_das_conversas(ids: set[int]) -> list[dict]:
    """O título de cada conversa (ou a primeira fala, como na lista). `privada`: tem algo selado."""
    if not ids:
        return []
    linhas = _con().execute(
        'SELECT c.id, c.titulo, c.criada, '
        "(SELECT texto FROM mensagens p WHERE p.conversa = c.id AND p.papel = 'pessoa' ORDER BY p.id LIMIT 1) AS primeira, "
        "(SELECT intima FROM mensagens p WHERE p.conversa = c.id AND p.papel = 'pessoa' ORDER BY p.id LIMIT 1) AS intima, "
        'EXISTS (SELECT 1 FROM mensagens x WHERE x.conversa = c.id AND x.privada = 1) AS privada '
        f"FROM conversas c WHERE c.id IN ({','.join(str(int(i)) for i in ids)})"
    )
    return [{'id': l['id'], 'criada': l['criada'], 'privada': bool(l['privada']),
             'titulo': _rotulo(l) or 'Conversa sem título'} for l in linhas]


def trocar_tema(de: list[str], para: str) -> None:
    with _con() as c:
        c.executemany('UPDATE memorias SET tema = ? WHERE tema = ?', [(para, d) for d in de])


def tema_da_memoria(memoria: int, tema: str) -> None:
    with _con() as c:
        c.execute('UPDATE memorias SET tema = ? WHERE id = ?', (tema, memoria))


def substituir_memoria(velha: int, nova: int) -> None:
    with _con() as c:
        c.execute('UPDATE memorias SET substituida_por = ? WHERE id = ? AND substituida_por IS NULL', (nova, velha))


def corrigir_memoria(memoria: int, texto: str) -> dict | None:
    """Troca o texto de uma memória que vale (o Matheus corrigindo pela tela).
    Privada continua selada. O vetor velho sai — ele descrevia o texto antigo
    — e a memória volta pra fila da busca por significado. O índice de busca
    textual acompanha sozinho (gatilho). None se a memória não existe ou já
    foi substituída."""
    with _con() as c:
        linha = c.execute(
            'SELECT privada FROM memorias WHERE id = ? AND substituida_por IS NULL', (memoria,)
        ).fetchone()
        if not linha:
            return None
        c.execute(
            'UPDATE memorias SET texto = ? WHERE id = ?',
            (cofre.selar(texto) if linha['privada'] else texto, memoria),
        )
        c.execute("DELETE FROM vetores WHERE tipo = 'memoria' AND ref = ?", (memoria,))
    if linha['privada']:
        _limpar_rastros(_con())  # o texto antigo não pode sobrar no -wal
    return next((m for m in memorias() if m['id'] == memoria), None)


def apagar_memoria(memoria: int) -> bool:
    """Esquece uma memória. Se ela tinha substituído outra ("Trabalha na Vale"
    no lugar de "Trabalha na Syngenta"), a antiga volta a valer: era a verdade
    antes dela. Sem isto, a antiga apontava pra uma memória que não existe mais
    e o banco recusava apagar (visto num teste, 08/11/2026)."""
    with _con() as c:
        c.execute(
            'UPDATE memorias SET substituida_por = (SELECT substituida_por FROM memorias WHERE id = ?) '
            'WHERE substituida_por = ?',
            (memoria, memoria),
        )
        c.execute("DELETE FROM vetores WHERE tipo = 'memoria' AND ref = ?", (memoria,))
        return c.execute('DELETE FROM memorias WHERE id = ?', (memoria,)).rowcount > 0


# — Vetores (busca por significado) —————————————————————————————————————————————

_ORIGEM = {'memoria': 'memorias', 'mensagem': 'mensagens'}


def sem_vetor(tipo: str, limite: int) -> list[dict]:
    """O que ainda não foi indexado. Mensagem vazia (resposta cortada no
    primeiro pedaço) não tem o que indexar."""
    tabela = _ORIGEM[tipo]
    linhas = _con().execute(
        f"SELECT o.id, o.texto FROM {tabela} o "
        f"LEFT JOIN vetores v ON v.tipo = ? AND v.ref = o.id "
        f"WHERE v.ref IS NULL AND o.texto != '' ORDER BY o.id LIMIT ?",
        (tipo, limite),
    )
    return [{**dict(l), 'texto': cofre.abrir(l['texto'])} for l in linhas]


def guardar_vetores(tipo: str, pares: list[tuple[int, bytes]]) -> None:
    with _con() as c:
        c.executemany(
            'INSERT OR REPLACE INTO vetores (tipo, ref, vetor) VALUES (?, ?, ?)',
            [(tipo, ref, vetor) for ref, vetor in pares],
        )


def vetores(tipo: str) -> list[tuple[int, bytes]]:
    return [(l['ref'], l['vetor']) for l in _con().execute('SELECT ref, vetor FROM vetores WHERE tipo = ?', (tipo,))]


def mensagens_por_id(ids: list[int]) -> list[dict]:
    if not ids:
        return []
    marcas = ','.join('?' * len(ids))
    linhas = _con().execute(
        f'SELECT m.id, m.conversa, m.papel, m.texto, m.criada, m.privada, m.intima, c.origem '
        f'FROM mensagens m JOIN conversas c ON c.id = m.conversa WHERE m.id IN ({marcas})',
        ids,
    )
    return [{**dict(l), 'texto': cofre.abrir(l['texto'])} for l in linhas]


def importadas_por_aprender() -> list[dict]:
    linhas = _con().execute(
        "SELECT id, origem, titulo, criada FROM conversas WHERE origem != 'solis' AND aprendida = 0 ORDER BY id"
    )
    return [dict(l) for l in linhas]


def marcar_aprendida(conversa: int) -> None:
    with _con() as c:
        c.execute('UPDATE conversas SET aprendida = 1 WHERE id = ?', (conversa,))


# — Conhecimento (os arquivos do Matheus) ————————————————————————————————————————

class Duplicado(Exception):
    """O mesmo arquivo (mesmo conteúdo) já está no Conhecimento."""

    def __init__(self, documento: int):
        super().__init__(documento)
        self.documento = documento


def adicionar_documento(
    nome: str, tipo: str, paginas: int | None, tamanho: int, hash_: str,
    trechos: list[tuple[int | None, str]], privado: bool = False, url: str | None = None,
    escaneadas: list[int] | None = None, original: bytes | None = None, capitulos: list[str] | None = None,
) -> int:
    """Guarda o documento e os trechos (página, texto), ainda sem vetor. As
    `escaneadas` (páginas que são imagem) ficam na fila do OCR, com o
    `original` guardado até a última ser lida."""
    existente = _con().execute('SELECT id FROM documentos WHERE hash = ?', (hash_,)).fetchone()
    if existente:
        raise Duplicado(existente['id'])
    selar = cofre.selar if privado else (lambda t: t)
    fila = sorted(set(escaneadas or []))
    if fila and original is None:
        raise ValueError('página escaneada sem o PDF original pra ler depois')
    with _con() as c:
        doc = c.execute(
            'INSERT INTO documentos (nome, tipo, paginas, bytes, hash, privado, criado, url, escaneadas, faltam, original) '
            'VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
            (
                selar(nome), tipo, paginas, tamanho, hash_, int(privado), _agora(), selar(url) if url else None,
                len(fila), json.dumps(fila) if fila else None,
                selar(base64.b64encode(original).decode()) if fila else None,
            ),
        ).lastrowid
        if capitulos:
            c.execute('INSERT INTO capitulos (documento, titulos) VALUES (?, ?)', (doc, selar(json.dumps(capitulos, ensure_ascii=False))))
        c.executemany(
            'INSERT INTO trechos (documento, ordem, pagina, texto) VALUES (?, ?, ?, ?)',
            [(doc, i, pagina, selar(texto)) for i, (pagina, texto) in enumerate(trechos)],
        )
    return doc


def documentos() -> list[dict]:
    """Do mais novo pro mais antigo, com quantos trechos têm e quantos já
    viraram vetor — a diferença é o "Indexando…" da tela."""
    linhas = _con().execute(
        'SELECT d.id, d.nome, d.tipo, d.paginas, d.bytes, d.privado, d.criado, d.url, d.escaneadas, d.faltam, '
        'EXISTS (SELECT 1 FROM capitulos c WHERE c.documento = d.id) AS livro, '
        'COUNT(t.id) AS trechos, COUNT(t.vetor) AS indexados '
        'FROM documentos d LEFT JOIN trechos t ON t.documento = d.id '
        'GROUP BY d.id ORDER BY d.criado DESC, d.id DESC'
    )
    docs, de = [], bases()
    for l in linhas:
        d = {**dict(l), 'nome': cofre.abrir(l['nome']), 'url': cofre.abrir(l['url']), 'privado': bool(l['privado']), 'livro': bool(l['livro']),
             'donos': sorted(de.get(l['id'], ()))}
        # `lidas` de `escaneadas`: o "Lendo as páginas escaneadas…" da tela.
        d['lidas'] = d['escaneadas'] - len(json.loads(d.pop('faltam') or '[]'))
        docs.append(d)
    return docs


def documentos_curtos() -> list[dict]:
    """Os documentos sem contar os trechos: pra quem só quer saber quais são (bases.py)."""
    return [{'id': l['id'], 'nome': cofre.abrir(l['nome']), 'paginas': l['paginas'], 'privado': bool(l['privado']), 'capitulos': _capitulos(l)}
            for l in _con().execute('SELECT id, nome, paginas, privado, titulos FROM documentos LEFT JOIN capitulos ON documento = id ORDER BY id DESC')]


def _capitulos(l) -> list[str]:
    try:
        return json.loads(cofre.abrir(l['titulos']) or '[]') if l['titulos'] else []
    except ValueError:
        return []


def bases() -> dict[int, set[str]]:
    """De cada documento com dono, os donos. O que não está aqui é de todos."""
    de: dict[int, set[str]] = {}
    for l in _con().execute('SELECT dono, documento FROM bases'):
        de.setdefault(l['documento'], set()).add(l['dono'])
    return de


def guardar_bases(documento: int, donos: set[str]) -> None:
    with _con() as c:
        c.execute('DELETE FROM bases WHERE documento = ?', (documento,))
        c.executemany('INSERT INTO bases (dono, documento) VALUES (?, ?)', [(d, documento) for d in sorted(donos)])


def buscar_documentos(busca: str) -> list[dict]:
    """Os documentos cujo nome ou texto tem todas as palavras da busca (por
    prefixo, sem acento). O texto das privadas não está no índice: nelas vale
    só o nome."""
    palavras = re.findall(r'\w+', busca)
    todos = documentos()
    if not palavras:
        return todos
    consulta = ' '.join(f'"{p}"*' for p in palavras)
    pelo_texto = {
        l['documento']
        for l in _con().execute(
            'SELECT DISTINCT t.documento FROM trechos_fts JOIN trechos t ON t.id = trechos_fts.rowid '
            'WHERE trechos_fts MATCH ?',
            (consulta,),
        )
    }
    procuradas = [_sem_acento(p) for p in palavras]

    def no_nome(d):
        tem = re.findall(r'\w+', _sem_acento(d['nome']))
        return all(any(t.startswith(p) for t in tem) for p in procuradas)

    return [d for d in todos if d['id'] in pelo_texto or no_nome(d)]


def apagar_documento(documento: int) -> bool:
    with _con() as c:
        privado = c.execute('SELECT privado FROM documentos WHERE id = ?', (documento,)).fetchone()
        if privado is None:
            return False
        # Os trechos antes, à mão: o gatilho que tira do índice roda em cada um.
        c.execute('DELETE FROM trechos WHERE documento = ?', (documento,))
        c.execute('DELETE FROM documentos WHERE id = ?', (documento,))
    if privado['privado']:
        _limpar_rastros(_con())
    return True


def marcar_documento_privado(documento: int, privado: bool) -> bool:
    """Sela (ou abre) o nome e os trechos e tira (ou põe) o texto no índice."""
    l = _con().execute('SELECT nome, url, privado, original FROM documentos WHERE id = ?', (documento,)).fetchone()
    if l is None:
        return False
    if bool(l['privado']) == privado:
        return True
    trechos = _con().execute('SELECT id, texto FROM trechos WHERE documento = ?', (documento,)).fetchall()
    k = _con().execute('SELECT titulos FROM capitulos WHERE documento = ?', (documento,)).fetchone()
    with _con() as c:
        if privado:
            c.execute(
                'UPDATE documentos SET privado = 1, nome = ?, url = ?, original = ? WHERE id = ?',
                (cofre.selar(l['nome']), cofre.selar(l['url']), cofre.selar(l['original']), documento),
            )
            if k:
                c.execute('UPDATE capitulos SET titulos = ? WHERE documento = ?', (cofre.selar(k['titulos']), documento))
            c.executemany('UPDATE trechos SET texto = ? WHERE id = ?', [(cofre.selar(t['texto']), t['id']) for t in trechos])
            c.executemany('DELETE FROM trechos_fts WHERE rowid = ?', [(t['id'],) for t in trechos])
        else:
            c.execute(
                'UPDATE documentos SET privado = 0, nome = ?, url = ?, original = ? WHERE id = ?',
                (cofre.abrir(l['nome']), cofre.abrir(l['url']), cofre.abrir(l['original']), documento),
            )
            if k:
                c.execute('UPDATE capitulos SET titulos = ? WHERE documento = ?', (cofre.abrir(k['titulos']), documento))
            abertos = [(t['id'], cofre.abrir(t['texto'])) for t in trechos]
            c.executemany('UPDATE trechos SET texto = ? WHERE id = ?', [(texto, i) for i, texto in abertos])
            c.executemany('INSERT INTO trechos_fts(rowid, texto) VALUES (?, ?)', abertos)
    if privado:
        _limpar_rastros(_con())
    return True


# — Tarefas —————————————————————————————————————————————————————————————————————

def _tarefa(l: sqlite3.Row) -> dict:
    d = {**dict(l), 'texto': cofre.abrir(l['texto']), 'privada': bool(l['privada'])}
    if 'origem' in d:
        d['origem'] = cofre.abrir(d['origem'])
    return d


_TAREFA = (
    'SELECT t.id, t.texto, t.prazo, t.hora, t.conversa, t.privada, t.criada, t.feita, pp.plano, c.titulo AS origem '
    'FROM tarefas t LEFT JOIN conversas c ON c.id = t.conversa LEFT JOIN plano_passos pp ON pp.tarefa = t.id '
)
# Com prazo antes, do mais perto pro mais longe; sem hora no fim do dia; sem
# prazo por último.
_ORDEM_TAREFAS = 'ORDER BY t.prazo IS NULL, t.prazo, t.hora IS NULL, t.hora, t.id'


def adicionar_tarefa(
    texto: str, prazo: str | None = None, hora: str | None = None, conversa: int | None = None, privada: bool = False
) -> int:
    with _con() as c:
        return c.execute(
            'INSERT INTO tarefas (texto, prazo, hora, conversa, privada, criada) VALUES (?, ?, ?, ?, ?, ?)',
            (cofre.selar(texto) if privada else texto, prazo, hora if prazo else None, conversa, int(privada), _agora()),
        ).lastrowid


def adicionar_lancamento(dia: str, centavos: int, tipo: str, categoria: str, descricao: str,
                         forma: str | None = None, conversa: int | None = None) -> int:
    """Um gasto ou uma entrada (financas.py). A descrição vai selada."""
    with _con() as c:
        return c.execute(
            'INSERT INTO lancamentos (dia, centavos, tipo, categoria, descricao, forma, conversa, criado) '
            'VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
            (dia, int(centavos), tipo, categoria, cofre.selar(descricao), forma, conversa, _agora()),
        ).lastrowid


# A origem: o título da conversa de onde o lançamento veio (a tela mostra "de:").
_LANCAMENTO = 'SELECT l.*, c.titulo AS origem FROM lancamentos l LEFT JOIN conversas c ON c.id = l.conversa '


def _lancamento(l) -> dict:
    descricao = cofre.abrir(l['descricao'])
    d = {'id': l['id'], 'dia': l['dia'], 'centavos': l['centavos'], 'tipo': l['tipo'], 'categoria': l['categoria'],
         'descricao': '' if descricao == cofre.ILEGIVEL else descricao, 'forma': l['forma'],
         'conversa': l['conversa'], 'criado': l['criado']}
    if 'origem' in l.keys():
        d['origem'] = cofre.abrir(l['origem']) if l['origem'] else None
    return d


def lancamentos(de: str, ate: str) -> list[dict]:
    """Os lançamentos de `de` a `ate` (AAAA-MM-DD, os dois inclusos), sem os apagados."""
    linhas = _con().execute(
        _LANCAMENTO + 'WHERE l.apagado IS NULL AND l.dia >= ? AND l.dia <= ? ORDER BY l.dia, l.id', (de, ate))
    return [_lancamento(l) for l in linhas]


def lancamento(id_: int) -> dict | None:
    l = _con().execute(_LANCAMENTO + 'WHERE l.id = ? AND l.apagado IS NULL', (id_,)).fetchone()
    return _lancamento(l) if l else None


def ultimo_lancamento() -> dict | None:
    l = _con().execute('SELECT * FROM lancamentos WHERE apagado IS NULL ORDER BY id DESC LIMIT 1').fetchone()
    return _lancamento(l) if l else None


_CAMPOS_LANCAMENTO = ('dia', 'centavos', 'tipo', 'categoria', 'descricao', 'forma')


def mudar_lancamento(id_: int, **campos) -> dict | None:
    """Muda dia, centavos, tipo, categoria, descrição (selada) ou forma. None se
    não existe ou foi apagado. Quem chama valida (main.py, a tela das finanças)."""
    novos = {k: v for k, v in campos.items() if k in _CAMPOS_LANCAMENTO}
    if 'descricao' in novos:
        novos['descricao'] = cofre.selar(novos['descricao'])
    if novos:
        with _con() as c:
            mudou = c.execute(
                f'UPDATE lancamentos SET {", ".join(f"{k} = ?" for k in novos)} WHERE id = ? AND apagado IS NULL',
                (*novos.values(), id_),
            ).rowcount
        if not mudou:
            return None
    return lancamento(id_)


def apagar_lancamento(id_: int) -> bool:
    with _con() as c:
        return c.execute('UPDATE lancamentos SET apagado = ? WHERE id = ? AND apagado IS NULL',
                         (_agora(), id_)).rowcount > 0


# — A linha do tempo (linha.py) ————————————————————————————————————————————————————
def mudancas(dias: int) -> dict:
    """O que mudou no computador nos últimos `dias`, das quatro fontes."""
    desde = (datetime.now(timezone.utc) - timedelta(days=dias)).isoformat(timespec='seconds')
    c = _con()
    acoes_ = []
    for l in c.execute(
            'SELECT a.quando, a.conversa, a.ferramenta, a.argumentos, a.resultado, (SELECT MAX(m.id) FROM mensagens m WHERE m.conversa = a.conversa '
            "AND m.papel = 'pessoa' AND m.criada <= a.quando) AS mensagem FROM acoes a WHERE a.quando > ? AND a.ok = 1 AND a.conversa IS NOT NULL "
            "AND (a.resultado LIKE 'aprovado%' OR a.resultado LIKE 'aceito pelo modo%' OR a.ferramenta LIKE 'git\\_%' ESCAPE '\\') ORDER BY a.id", (desde,)):
        acoes_.append({**dict(l), 'argumentos': json.loads(l['argumentos']),
                       'texto': re.sub(r'^(?:aprovado(?: sempre)?|aceito pelo modo): ', '', l['resultado'])[:300]})
    return {'copias': [dict(l) for l in c.execute('SELECT conversa, mensagem, caminho, existia, quando FROM copias_volta WHERE quando > ? ORDER BY id', (desde,))],
            'operacoes': [dict(l) for l in c.execute('SELECT conversa, mensagem, tipo, origem, destino, quando FROM operacoes_volta WHERE quando > ? ORDER BY id', (desde,))],
            'pontos': [dict(l) for l in c.execute('SELECT conversa, mensagem, quando FROM pontos_volta WHERE mudou = 1 AND quando > ?', (desde,))],
            'acoes': acoes_}


def quem_fez(chaves: list[tuple[int, int]]) -> dict[tuple[int, int], dict]:
    """De cada (conversa, fala): quem respondeu, com qual cérebro, e o pedido."""
    saida, c = {}, _con()
    for conversa, mensagem in chaves:
        p = c.execute('SELECT texto, privada FROM mensagens WHERE id = ?', (mensagem,)).fetchone()
        r = c.execute("SELECT cerebro, personalidade FROM mensagens WHERE conversa = ? AND id > ? AND papel = 'solis' ORDER BY id LIMIT 1", (conversa, mensagem)).fetchone()
        a = c.execute('SELECT a.id, a.nome FROM vezes v JOIN agentes a ON a.id = v.agente WHERE v.conversa = ?', (conversa,)).fetchone()
        auto = c.execute('SELECT nome FROM automacoes WHERE diario = ? UNION SELECT a.nome FROM automacao_vezes v JOIN automacoes a ON a.id = v.automacao '
                         'WHERE v.conversa = ?', (conversa, conversa)).fetchone()
        saida[(conversa, mensagem)] = {
            'agente': a['id'] if a else None, 'quem': a['nome'] if a else f'Automação {auto[0]}' if auto else 'Solis',
            'cerebro': r['cerebro'] if r and r['cerebro'] != 'solis' else None,
            'pedido': '' if not p else 'Mensagem privada' if p['privada'] else _titulo(cofre.abrir(p['texto']) or '')}
    return saida


# — As automações (automacoes.py) ——————————————————————————————————————————————————
def _automacao(l) -> dict:
    return {**dict(l), **{k: json.loads(l[k]) for k in ('gatilho', 'passos', 'estado')}, 'ativa': bool(l['ativa'])}


def criar_automacao(a: dict, estado: dict) -> dict:
    with _con() as c:
        id_ = c.execute('INSERT INTO automacoes (nome, gatilho, passos, estado, criada) VALUES (?, ?, ?, ?, ?)',
                        (a['nome'], *(json.dumps(x, ensure_ascii=False) for x in (a['gatilho'], a['passos'], estado)), _agora())).lastrowid
    return automacao(id_)


def automacoes() -> list[dict]:
    return [_automacao(l) for l in _con().execute('SELECT * FROM automacoes ORDER BY id')]


def automacao(id_: int) -> dict | None:
    l = _con().execute('SELECT * FROM automacoes WHERE id = ?', (id_,)).fetchone()
    return _automacao(l) if l else None


def mudar_automacao(id_: int, **campos) -> None:
    campos = {k: json.dumps(v, ensure_ascii=False) if k in ('gatilho', 'passos', 'estado') else v for k, v in campos.items()
              if k in ('nome', 'gatilho', 'passos', 'estado', 'ativa', 'diario')}
    with _con() as c:
        c.execute(f'UPDATE automacoes SET {", ".join(f"{k} = ?" for k in campos)} WHERE id = ?', (*campos.values(), id_))


def apagar_automacao(id_: int) -> bool:
    with _con() as c:
        return c.execute('DELETE FROM automacoes WHERE id = ?', (id_,)).rowcount > 0


def registrar_vez_da_automacao(id_: int, o_que: str, resultado: str, ok: bool, conversa: int | None) -> None:
    with _con() as c:
        if c.execute('SELECT 1 FROM automacoes WHERE id = ?', (id_,)).fetchone():  # apagada no meio
            c.execute('INSERT INTO automacao_vezes (automacao, o_que, resultado, ok, conversa, quando) VALUES (?, ?, ?, ?, ?, ?)',
                      (id_, o_que, resultado, int(ok), conversa, _agora()))


def vezes_da_automacao(id_: int, limite: int = 20) -> list[dict]:
    return [{**dict(l), 'ok': bool(l['ok'])} for l in _con().execute(
        'SELECT * FROM automacao_vezes WHERE automacao = ? ORDER BY id DESC LIMIT ?', (id_, limite))]


def vezes_da_automacao_hoje(id_: int) -> int:
    desde = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat(timespec='seconds')
    return _con().execute('SELECT COUNT(*) FROM automacao_vezes WHERE automacao = ? AND quando > ?', (id_, desde)).fetchone()[0]


# — O treino (treino.py) ——————————————————————————————————————————————————————————
def _registro(l) -> dict | None:
    texto = cofre.abrir(l['dados'])
    return None if texto == cofre.ILEGIVEL else {**json.loads(texto), 'id': l['id'], 'dia': l['dia']}


def registrar_treino(tipo: str, dia: str, dados: dict) -> dict:
    with _con() as c:
        id_ = c.execute('INSERT INTO treino (tipo, dia, dados, criado) VALUES (?, ?, ?, ?)',
                        (tipo, dia, cofre.selar(json.dumps(dados, ensure_ascii=False)), _agora())).lastrowid
    return {**dados, 'id': id_, 'dia': dia}


def registros_de_treino(tipo: str, de: str = '', ate: str = '9999') -> list[dict]:
    linhas = _con().execute('SELECT * FROM treino WHERE tipo = ? AND dia >= ? AND dia <= ? ORDER BY dia, id', (tipo, de, ate))
    return [r for l in linhas if (r := _registro(l))]


def mudar_registro_de_treino(id_: int, dados: dict) -> dict:
    with _con() as c:
        c.execute('UPDATE treino SET dados = ? WHERE id = ?', (cofre.selar(json.dumps(dados, ensure_ascii=False)), id_))
        return _registro(c.execute('SELECT * FROM treino WHERE id = ?', (id_,)).fetchone())


def apagar_registro_de_treino(id_: int) -> bool:
    with _con() as c:
        return c.execute('DELETE FROM treino WHERE id = ?', (id_,)).rowcount > 0


def tarefa(id_: int) -> dict | None:
    l = _con().execute(_TAREFA + 'WHERE t.id = ?', (id_,)).fetchone()
    return _tarefa(l) if l else None


def tarefas(feitas_desde: str | None = None) -> list[dict]:
    """As abertas, e as feitas desde `feitas_desde` (UTC) — a tela mostra riscada
    a que foi feita hoje, e a de ontem já sai da lista (continua no banco)."""
    linhas = _con().execute(
        _TAREFA + 'WHERE t.feita IS NULL OR t.feita >= ? ' + _ORDEM_TAREFAS, (feitas_desde or '9999',)
    )
    return [_tarefa(l) for l in linhas]


def tarefas_abertas(limite: int) -> list[dict]:
    """As abertas mais próximas do prazo — o que vai no pedido ao modelo."""
    return [_tarefa(l) for l in _con().execute(_TAREFA + 'WHERE t.feita IS NULL ' + _ORDEM_TAREFAS + ' LIMIT ?', (limite,))]


def tarefas_da_conversa(conversa: int) -> list[dict]:
    """As tarefas que nasceram de uma conversa (a ata de uma reunião), feitas ou
    não, na ordem em que foram anotadas."""
    return [_tarefa(l) for l in _con().execute(_TAREFA + 'WHERE t.conversa = ? ORDER BY t.id', (conversa,))]


def mudar_tarefa(id_: int, **campos) -> dict | None:
    """Muda texto, prazo, hora ou feita (bool). None se não existe. Prazo vazio
    leva a hora junto: hora sem dia não diz nada."""
    atual = _con().execute('SELECT privada, prazo, hora FROM tarefas WHERE id = ?', (id_,)).fetchone()
    if atual is None:
        return None
    novos = {}
    if 'texto' in campos:
        novos['texto'] = cofre.selar(campos['texto']) if atual['privada'] else campos['texto']
    if 'prazo' in campos:
        novos['prazo'] = campos['prazo'] or None
    if 'hora' in campos:
        novos['hora'] = campos['hora'] or None
    if not novos.get('prazo', atual['prazo'] if 'prazo' not in campos else None):
        novos['hora'] = None
    if 'feita' in campos:
        novos['feita'] = _agora() if campos['feita'] else None
    if novos:
        with _con() as c:
            c.execute(
                f'UPDATE tarefas SET {", ".join(f"{k} = ?" for k in novos)} WHERE id = ?', (*novos.values(), id_)
            )
    return tarefa(id_)


# — Planos (planos.py) ——————————————————————————————————————————————————————————

def _plano(l: sqlite3.Row) -> dict:
    return {**dict(l), 'titulo': cofre.abrir(l['titulo']), 'medida': cofre.abrir(l['medida'])}


def criar_plano(titulo: str, medida: str, prazo: str | None, quem: str) -> int:
    with _con() as c:
        return c.execute('INSERT INTO planos (titulo, medida, prazo, quem, criado) VALUES (?, ?, ?, ?, ?)',
                         (cofre.selar(titulo), cofre.selar(medida), prazo, quem, _agora())).lastrowid


def ligar_ao_plano(tarefa: int, plano: int) -> None:
    with _con() as c:
        c.execute('INSERT OR REPLACE INTO plano_passos (tarefa, plano) VALUES (?, ?)', (tarefa, plano))


def plano(id_: int) -> dict | None:
    l = _con().execute('SELECT * FROM planos WHERE id = ?', (id_,)).fetchone()
    return _plano(l) if l else None


def planos_abertos() -> list[dict]:
    return [_plano(l) for l in _con().execute('SELECT * FROM planos WHERE fechado IS NULL ORDER BY id DESC')]


def passos_do_plano(id_: int) -> list[dict]:
    return [_tarefa(l) for l in _con().execute(_TAREFA + 'WHERE pp.plano = ? ' + _ORDEM_TAREFAS, (id_,))]


def fechar_plano(id_: int) -> None:
    with _con() as c:
        c.execute('UPDATE planos SET fechado = ? WHERE id = ?', (_agora(), id_))


def apagar_tarefa(id_: int) -> bool:
    with _con() as c:
        return c.execute('DELETE FROM tarefas WHERE id = ?', (id_,)).rowcount > 0


# — Compromissos ————————————————————————————————————————————————————————————————

_COMPROMISSO = (
    'SELECT m.id, m.titulo, m.dia, m.hora, m.duracao, m.onde, m.conversa, m.privado, m.criado, c.titulo AS origem, '
    'r.regra, r.ate, r.sem '
    'FROM compromissos m LEFT JOIN conversas c ON c.id = m.conversa LEFT JOIN repeticoes r ON r.compromisso = m.id '
)


def _compromisso(l: sqlite3.Row) -> dict:
    """Com `repete` ("toda terça", None se é uma vez só), `desde` (o primeiro
    dia da série) e `ate` (o último, None sem fim)."""
    d = {**dict(l), 'privado': bool(l['privado'])}
    for campo in ('titulo', 'onde', 'origem'):
        d[campo] = cofre.abrir(d[campo])
    regra, _ = d.pop('regra'), d.pop('sem')
    return {**d, 'repete': repeticao.dizer(json.loads(regra)) if regra else None, 'desde': d['dia'] if regra else None}


def adicionar_compromisso(
    titulo: str, dia: str, hora: str | None = None, duracao: int | None = None, onde: str | None = None,
    conversa: int | None = None, privado: bool = False, repete: dict | None = None, ate: str | None = None,
) -> int:
    """`repete`: a regra (repeticao.py); o primeiro dia é o da regra em `dia` ou depois."""
    with _con() as c:
        return _por_compromisso(c, {'titulo': titulo, 'dia': dia, 'hora': hora, 'duracao': duracao, 'onde': onde},
                                conversa, privado, _agora(), repete, ate)


def _por_compromisso(c, campos: dict, conversa, privado: bool, criado: str, regra: dict | None = None,
                     ate: str | None = None, sem: list[str] | None = None) -> int:
    selar = cofre.selar if privado else (lambda t: t)
    dia = repeticao.primeira(regra, campos['dia']) if regra else campos['dia']
    id_ = c.execute(
        'INSERT INTO compromissos (titulo, dia, hora, duracao, onde, conversa, privado, criado) '
        'VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
        (selar(campos['titulo']), dia, campos['hora'] or None, campos['duracao'] or None,
         selar(campos['onde']) if campos['onde'] else None, conversa, int(privado), criado),
    ).lastrowid
    if regra:
        c.execute('INSERT INTO repeticoes (compromisso, regra, ate, sem) VALUES (?, ?, ?, ?)',
                  (id_, json.dumps(regra), ate, json.dumps(sem or [])))
    return id_


def compromisso(id_: int) -> dict | None:
    l = _con().execute(_COMPROMISSO + 'WHERE m.id = ?', (id_,)).fetchone()
    return _compromisso(l) if l else None


def compromissos(de: str, ate: str, limite: int = 500) -> list[dict]:
    """Os compromissos de `de` a `ate` (datas AAAA-MM-DD, as duas inclusas), o
    dia inteiro primeiro. O que se repete vem uma vez por dia em que cai, com o
    `dia` dele e o mesmo id."""
    itens = []
    for l in _con().execute(_COMPROMISSO + 'WHERE (r.regra IS NULL AND m.dia BETWEEN ? AND ?) OR '
                            '(r.regra IS NOT NULL AND m.dia <= ? AND (r.ate IS NULL OR r.ate >= ?))', (de, ate, ate, de)):
        c = _compromisso(l)
        dias = [c['dia']] if not l['regra'] else repeticao.dias_entre(
            json.loads(l['regra']), l['dia'], l['ate'], json.loads(l['sem']), de, ate)
        itens += [{**c, 'dia': d} for d in dias]
    itens.sort(key=lambda c: (c['dia'], c['hora'] is not None, c['hora'] or '', c['id']))
    return itens[:limite]


def mudar_compromisso(id_: int, ocorrencia: str | None = None, so_este: bool = False, **campos) -> dict | None:
    """Muda título, dia, hora, duração, lugar, `repete` (a regra, ou None pra
    deixar de repetir) ou `ate`. None se não existe.

    Num que se repete, `ocorrencia` é o dia em que ele mexeu. Com `so_este`, só
    aquele dia muda (sai da série e vira um solto); sem, muda dali pra frente, e
    os dias que já passaram ficam como foram. Sem `ocorrencia`, a série inteira."""
    with _con() as c:
        l = c.execute(_COMPROMISSO + 'WHERE m.id = ?', (id_,)).fetchone()
        if l is None:
            return None
        regra = json.loads(l['regra']) if l['regra'] else None
        sem, desde = json.loads(l['sem'] or '[]'), l['dia']
        if not regra or ocorrencia is None:
            ocorrencia = desde
        elif not repeticao.dias_entre(regra, desde, l['ate'], sem, ocorrencia, ocorrencia):
            return None
        novos = {**{k: _compromisso(l)[k] for k in ('titulo', 'hora', 'duracao', 'onde')}, 'dia': ocorrencia,
                 **{k: v for k, v in campos.items() if k in ('titulo', 'dia', 'hora', 'duracao', 'onde')}}
        if regra and so_este:
            c.execute('UPDATE repeticoes SET sem = ? WHERE compromisso = ?', (json.dumps([*sem, ocorrencia]), id_))
            return _depois(c, _por_compromisso(c, novos, l['conversa'], bool(l['privado']), _agora()))
        nova = campos['repete'] if 'repete' in campos else regra and repeticao.acompanhar(regra, ocorrencia, novos['dia'])
        ate = campos.get('ate', l['ate'])
        if ocorrencia > desde:  # dali pra frente: a série velha para na véspera
            _parar_antes(c, id_, ocorrencia)
            return _depois(c, _por_compromisso(c, novos, l['conversa'], bool(l['privado']), _agora(), nova, ate, sem))
        selar = cofre.selar if l['privado'] else (lambda t: t)
        c.execute('UPDATE compromissos SET titulo = ?, dia = ?, hora = ?, duracao = ?, onde = ? WHERE id = ?',
                  (selar(novos['titulo']), repeticao.primeira(nova, novos['dia']) if nova else novos['dia'],
                   novos['hora'] or None, novos['duracao'] or None, selar(novos['onde']) if novos['onde'] else None, id_))
        c.execute('DELETE FROM repeticoes WHERE compromisso = ?', (id_,))
        if nova:
            c.execute('INSERT INTO repeticoes (compromisso, regra, ate, sem) VALUES (?, ?, ?, ?)',
                      (id_, json.dumps(nova), ate, json.dumps(sem)))
        return _depois(c, id_)


def _depois(c, id_: int) -> dict:
    return _compromisso(c.execute(_COMPROMISSO + 'WHERE m.id = ?', (id_,)).fetchone())


def _parar_antes(c, id_: int, dia: str) -> None:
    vespera = (date.fromisoformat(dia) - timedelta(days=1)).isoformat()
    c.execute('UPDATE repeticoes SET ate = ? WHERE compromisso = ?', (vespera, id_))


def apagar_compromisso(id_: int, ocorrencia: str | None = None, so_este: bool = False) -> bool:
    """Num que se repete, com `ocorrencia`: só aquele dia (`so_este`) ou dali pra
    frente. Sem ela, tudo."""
    with _con() as c:
        l = c.execute(_COMPROMISSO + 'WHERE m.id = ?', (id_,)).fetchone()
        if l is None:
            return False
        if l['regra'] and ocorrencia:
            sem = json.loads(l['sem'])
            if not repeticao.dias_entre(json.loads(l['regra']), l['dia'], l['ate'], sem, ocorrencia, ocorrencia):
                return False
            if so_este:
                c.execute('UPDATE repeticoes SET sem = ? WHERE compromisso = ?', (json.dumps([*sem, ocorrencia]), id_))
                return True
            if ocorrencia > l['dia']:
                _parar_antes(c, id_, ocorrencia)
                return True
        return c.execute('DELETE FROM compromissos WHERE id = ?', (id_,)).rowcount > 0


# — Avisos ——————————————————————————————————————————————————————————————————————————

def avisos_mostrados() -> set[str]:
    return {l['chave'] for l in _con().execute('SELECT chave FROM avisos')}


def marcar_aviso(chave: str) -> None:
    """Anota o aviso mostrado. Os de mais de 30 dias saem: nenhum aviso volta a
    valer depois de tanto tempo, e a tabela não cresce pra sempre."""
    with _con() as c:
        c.execute('INSERT OR IGNORE INTO avisos (chave, mostrado) VALUES (?, ?)', (chave, _agora()))
        limite = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat(timespec='seconds')
        c.execute('DELETE FROM avisos WHERE mostrado < ?', (limite,))


def registrar_acao(conversa: int | None, ferramenta: str, argumentos: dict, resultado: str, ok: bool) -> None:
    """Uma linha no registro do que o Solis fez no computador. O de mais de 90
    dias sai."""
    with _con() as c:
        c.execute(
            'INSERT INTO acoes (quando, conversa, ferramenta, argumentos, resultado, ok) VALUES (?, ?, ?, ?, ?, ?)',
            (_agora(), conversa, ferramenta, json.dumps(argumentos, ensure_ascii=False), resultado, int(ok)),
        )
        limite = (datetime.now(timezone.utc) - timedelta(days=90)).isoformat(timespec='seconds')
        c.execute('DELETE FROM acoes WHERE quando < ?', (limite,))


MODOS = ('pedir', 'aceitar', 'planejar', 'entrevistar')


def projeto_da_conversa(conversa: int) -> dict:
    """{'pasta': a pasta onde o Claude trabalha (a do projeto, se a conversa
    está num; senão a dela) ou None, 'modo': pedir | aceitar | planejar,
    'projeto': {'id', 'nome'} ou None}."""
    l = _con().execute(
        'SELECT pc.pasta, pc.modo, pc.projeto, p.nome, p.pasta, e.id, e.estado, e.sub FROM projetos_conversa pc '
        'LEFT JOIN projetos p ON p.id = pc.projeto LEFT JOIN entregas e ON e.conversa = pc.conversa WHERE pc.conversa = ?', (conversa,)
    ).fetchone()
    if not l:
        return {'pasta': None, 'modo': 'pedir', 'projeto': None}
    if l[2] is not None and l[3] is not None:
        # A conversa de uma entrega trabalha na cópia dela, e não na pasta do projeto (entregas.py).
        if l[5] is not None and l[6] not in ('pronta', 'descartada') and (copia := pasta_da_copia(l[5]) / l[7]).is_dir():
            return {'pasta': str(copia), 'modo': l[1], 'projeto': {'id': l[2], 'nome': l[3]}, 'entrega': l[5]}
        return {'pasta': l[4], 'modo': l[1], 'projeto': {'id': l[2], 'nome': l[3]}}
    return {'pasta': l[0], 'modo': l[1], 'projeto': None}


_MANTER = object()


def guardar_projeto(conversa: int, pasta: str | None, modo: str, projeto=_MANTER) -> dict:
    """A pasta solta e o modo da conversa; `projeto`: o id (None tira do
    projeto). Sem `projeto`, o vínculo que havia fica."""
    if modo not in MODOS:
        raise ValueError('modo')
    with _con() as c:
        if projeto is _MANTER:
            l = c.execute('SELECT projeto FROM projetos_conversa WHERE conversa = ?', (conversa,)).fetchone()
            projeto = l[0] if l else None
        c.execute(
            'INSERT INTO projetos_conversa (conversa, pasta, modo, quando, projeto) VALUES (?, ?, ?, ?, ?) '
            'ON CONFLICT(conversa) DO UPDATE SET pasta = excluded.pasta, modo = excluded.modo, '
            'quando = excluded.quando, projeto = excluded.projeto',
            (conversa, pasta, modo, _agora(), projeto),
        )
    return projeto_da_conversa(conversa)


def guardar_modo(conversa: int, modo: str) -> dict:
    """Só o modo (o plano aprovado volta pra "pedir"): pasta e projeto ficam."""
    with _con() as c:
        l = c.execute('SELECT pasta FROM projetos_conversa WHERE conversa = ?', (conversa,)).fetchone()
    return guardar_projeto(conversa, l[0] if l else None, modo)


# — Entregas (entregas.py) ———————————————————————————————————————————————————————————
def pasta_da_copia(id_: int) -> Path:
    """A cópia separada do projeto em que a entrega trabalha. Sai do número dela: nada a corrigir quando o banco muda de máquina.
    É do repositório inteiro; `sub` é onde o projeto fica dentro dele."""
    return pasta() / 'entregas' / str(id_)


def _entrega(l) -> dict:
    return {**dict(l), 'so_ele': bool(l['so_ele']), 'preparada': bool(l['preparada']), 'depende': json.loads(l['depende']),
            'conferida': json.loads(l['conferida']) if l['conferida'] else None}


def entregas(projeto_: int | None = None, estados: tuple[str, ...] = ()) -> list[dict]:
    onde, args = [], []
    if projeto_ is not None:
        onde.append('projeto = ?')
        args.append(projeto_)
    if estados:
        onde.append(f'estado IN ({",".join("?" * len(estados))})')
        args += estados
    return [_entrega(l) for l in _con().execute(
        'SELECT * FROM entregas' + (' WHERE ' + ' AND '.join(onde) if onde else '') + ' ORDER BY id', args)]


def entrega_voltou(id_: int) -> None:
    with _con() as c:
        c.execute('INSERT INTO entregas_voltas (entrega, quando) VALUES (?, ?)', (id_, _agora()))


def entregas_julgadas() -> list[dict]:
    """As que alguém fez e ele aceitou ou recusou, com quantas vezes cada uma voltou."""
    return [dict(l) for l in _con().execute(
        'SELECT e.id, e.estado, COALESCE((SELECT agente FROM vezes WHERE conversa = e.conversa), e.agente) AS agente, e.feita_por, e.corrida, (SELECT COUNT(*) FROM entregas_voltas v WHERE v.entrega = e.id) AS voltou '
        "FROM entregas e WHERE e.feita_por IS NOT NULL AND e.estado IN ('pronta', 'descartada') "
        # As de uma ordem que ele nem viu: a que entrou sozinha (a não ser que ele a desfaça) e a que não tinha o que fazer.
        "AND NOT EXISTS (SELECT 1 FROM entregas_ordem o WHERE o.entrega = e.id AND (o.fim = 'nada' OR o.fim = 'sozinha' AND e.estado = 'pronta')) ORDER BY e.id")]


def entrega(id_: int) -> dict | None:
    l = _con().execute('SELECT * FROM entregas WHERE id = ?', (id_,)).fetchone()
    return _entrega(l) if l else None


def entrega_da_conversa(conversa: int) -> dict | None:
    l = _con().execute('SELECT * FROM entregas WHERE conversa = ?', (conversa,)).fetchone()
    return _entrega(l) if l else None


def criar_entrega(projeto_: int, titulo: str, pedido: str, pronta_quando: str = '', *, estado: str = 'fila', agente_: int | None = None,
                  cerebro: str | None = None, modelo: str | None = None, so_ele: bool = False, depende: list[int] | None = None,
                  corrida: str | None = None) -> dict:
    agora = _agora()
    with _con() as c:
        id_ = c.execute(
            'INSERT INTO entregas (projeto, titulo, pedido, pronta_quando, estado, agente, cerebro, modelo, so_ele, depende, corrida, criada, atualizada) '
            'VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
            (projeto_, titulo, pedido, pronta_quando, estado, agente_, cerebro, modelo if cerebro else None, int(so_ele), json.dumps(depende or []),
             corrida, agora, agora)).lastrowid
        c.execute('UPDATE projetos SET atualizado = ? WHERE id = ?', (agora, projeto_))
    return entrega(id_)


_DA_ENTREGA = {'titulo', 'pedido', 'pronta_quando', 'agente', 'cerebro', 'modelo', 'so_ele', 'depende', 'corrida', 'estado', 'motivo', 'volta', 'quedas',
               'tentativas', 'recado', 'conversa', 'base', 'sub', 'preparada', 'feita_por', 'conferida', 'commit_final'}


def mudar_entrega(id_: int, **campos) -> dict | None:
    if ruins := set(campos) - _DA_ENTREGA:
        raise ValueError(f'campos da entrega: {ruins}')
    if not campos:
        return entrega(id_)
    valores = {k: json.dumps(v, ensure_ascii=False) if k in ('depende', 'conferida') and v is not None else v for k, v in campos.items()}
    with _con() as c:
        c.execute(f'UPDATE entregas SET {", ".join(f"{k} = ?" for k in valores)}, atualizada = ? WHERE id = ?', (*valores.values(), _agora(), id_))
    return entrega(id_)


def apagar_entrega(id_: int) -> bool:
    with _con() as c:
        return c.execute('DELETE FROM entregas WHERE id = ?', (id_,)).rowcount > 0


def licoes(de: str, dono: int) -> list[dict]:
    """`de`: 'projeto' ou 'agente' (licoes.py)."""
    coluna = {'projeto': 'projeto', 'agente': 'agente'}[de]
    return [dict(l) for l in _con().execute(f'SELECT id, texto, entrega, quando FROM licoes WHERE {coluna} = ? ORDER BY id', (dono,))]


def nova_licao(de: str, dono: int, texto: str, entrega_: int | None = None) -> None:
    coluna = {'projeto': 'projeto', 'agente': 'agente'}[de]
    with _con() as c:
        c.execute(f'INSERT INTO licoes ({coluna}, texto, entrega, quando) VALUES (?, ?, ?, ?)', (dono, texto, entrega_, _agora()))


def tirar_licao(de: str, dono: int, id_: int) -> bool:
    coluna = {'projeto': 'projeto', 'agente': 'agente'}[de]
    with _con() as c:
        return c.execute(f'DELETE FROM licoes WHERE id = ? AND {coluna} = ?', (id_, dono)).rowcount > 0


def combinado(projeto_: int) -> dict:
    """O que o projeto pede de toda entrega: pra que ele existe, o comando que prepara a cópia e o que a confere."""
    l = _con().execute('SELECT objetivo, preparar, conferir FROM projeto_entrega WHERE projeto = ?', (projeto_,)).fetchone()
    return dict(l) if l else {'objetivo': '', 'preparar': '', 'conferir': ''}


def guardar_combinado(projeto_: int, objetivo: str, preparar: str, conferir: str) -> dict:
    with _con() as c:
        c.execute('INSERT INTO projeto_entrega (projeto, objetivo, preparar, conferir) VALUES (?, ?, ?, ?) ON CONFLICT(projeto) DO UPDATE SET '
                  'objetivo = excluded.objetivo, preparar = excluded.preparar, conferir = excluded.conferir', (projeto_, objetivo, preparar, conferir))
    return combinado(projeto_)


# — Projetos ————————————————————————————————————————————————————————————————————
def _projeto(l) -> dict:
    return {'id': l[0], 'nome': l[1], 'instrucoes': l[2], 'pasta': l[3], 'criado': l[4], 'atualizado': l[5]}


def projetos() -> list[dict]:
    """Os projetos, o mais mexido primeiro, com quantos arquivos e conversas."""
    linhas = _con().execute(
        'SELECT p.id, p.nome, p.instrucoes, p.pasta, p.criado, p.atualizado, '
        '(SELECT COUNT(*) FROM projeto_arquivos a WHERE a.projeto = p.id), '
        '(SELECT COUNT(*) FROM projetos_conversa pc WHERE pc.projeto = p.id) '
        'FROM projetos p ORDER BY p.atualizado DESC, p.id DESC'
    ).fetchall()
    return [{**_projeto(l), 'arquivos': l[6], 'conversas': l[7]} for l in linhas]


def projeto(id_: int) -> dict | None:
    """Um projeto com a lista dos arquivos fixos."""
    l = _con().execute(
        'SELECT id, nome, instrucoes, pasta, criado, atualizado FROM projetos WHERE id = ?', (id_,)
    ).fetchone()
    if not l:
        return None
    arquivos = [
        {'id': a[0], 'nome': a[1], 'caminho': a[2], 'tipo': a[3], 'tamanho': a[4]}
        for a in _con().execute(
            'SELECT id, nome, caminho, tipo, tamanho FROM projeto_arquivos WHERE projeto = ? ORDER BY id', (id_,))
    ]
    return {**_projeto(l), 'arquivos': arquivos}


def criar_projeto(nome: str, instrucoes: str = '', pasta: str | None = None) -> dict:
    agora = _agora()
    with _con() as c:
        id_ = c.execute(
            'INSERT INTO projetos (nome, instrucoes, pasta, criado, atualizado) VALUES (?, ?, ?, ?, ?)',
            (nome.strip(), instrucoes, pasta, agora, agora),
        ).lastrowid
    return projeto(id_)


def editar_projeto(id_: int, nome: str, instrucoes: str, pasta: str | None) -> dict | None:
    with _con() as c:
        n = c.execute(
            'UPDATE projetos SET nome = ?, instrucoes = ?, pasta = ?, atualizado = ? WHERE id = ?',
            (nome.strip(), instrucoes, pasta, _agora(), id_),
        ).rowcount
    return projeto(id_) if n else None


def conversas_do_projeto(id_: int) -> list[int]:
    return [l[0] for l in _con().execute('SELECT conversa FROM projetos_conversa WHERE projeto = ?', (id_,))]


def apagar_projeto(id_: int) -> list[str]:
    """Apaga o projeto e o registro dos arquivos; devolve os caminhos (a rota
    apaga do disco). As conversas ficam, sem projeto."""
    caminhos = [a['caminho'] for a in (projeto(id_) or {}).get('arquivos', [])]
    with _con() as c:
        c.execute('UPDATE projetos_conversa SET projeto = NULL WHERE projeto = ?', (id_,))
        # As ordens dele saem junto: sem o projeto, elas rodariam como uma conversa qualquer.
        c.execute('DELETE FROM agendadas WHERE id IN (SELECT agendada FROM ordens WHERE projeto = ?)', (id_,))
        c.execute('DELETE FROM projetos WHERE id = ?', (id_,))
    return caminhos


def adicionar_arquivo_projeto(id_: int, nome: str, caminho: str, tipo: str, tamanho: int) -> dict:
    with _con() as c:
        aid = c.execute(
            'INSERT INTO projeto_arquivos (projeto, nome, caminho, tipo, tamanho, criado) VALUES (?, ?, ?, ?, ?, ?)',
            (id_, nome, caminho, tipo, tamanho, _agora()),
        ).lastrowid
        c.execute('UPDATE projetos SET atualizado = ? WHERE id = ?', (_agora(), id_))
    return {'id': aid, 'nome': nome, 'caminho': caminho, 'tipo': tipo, 'tamanho': tamanho}


def remover_arquivo_projeto(id_: int, arquivo: int) -> str | None:
    """Tira o arquivo do projeto; devolve o caminho (a rota apaga do disco)."""
    with _con() as c:
        l = c.execute('SELECT caminho FROM projeto_arquivos WHERE id = ? AND projeto = ?', (arquivo, id_)).fetchone()
        if not l:
            return None
        c.execute('DELETE FROM projeto_arquivos WHERE id = ?', (arquivo,))
        c.execute('UPDATE projetos SET atualizado = ? WHERE id = ?', (_agora(), id_))
    return l[0]


def projetos_recentes(limite: int = 8) -> list[str]:
    """As pastas de projeto usadas, da mais recente pra mais antiga, sem repetir."""
    linhas = _con().execute(
        'SELECT pasta, MAX(quando) AS q FROM projetos_conversa WHERE pasta IS NOT NULL GROUP BY pasta ORDER BY q DESC LIMIT ?',
        (limite,),
    )
    return [l[0] for l in linhas]


def sessao_claude(conversa: int) -> str | None:
    linha = _con().execute('SELECT sessao FROM sessoes_claude WHERE conversa = ?', (conversa,)).fetchone()
    return linha[0] if linha else None


def guardar_sessao_claude(conversa: int, sessao: str) -> None:
    with _con() as c:
        c.execute(
            'INSERT INTO sessoes_claude (conversa, sessao, quando) VALUES (?, ?, ?) '
            'ON CONFLICT(conversa) DO UPDATE SET sessao = excluded.sessao, quando = excluded.quando',
            (conversa, sessao, _agora()),
        )


def esquecer_sessao_claude(conversa: int) -> None:
    with _con() as c:
        c.execute('DELETE FROM sessoes_claude WHERE conversa = ?', (conversa,))


def guardar_ponto(conversa: int, sessao: str, uuid: str, pasta: str) -> None:
    """O ponto de volta da fala que o Claude está respondendo: a última da pessoa
    na conversa (é guardada antes de perguntar a qualquer modelo)."""
    with _con() as c:
        linha = c.execute(
            "SELECT MAX(id) FROM mensagens WHERE conversa = ? AND papel = 'pessoa'", (conversa,)
        ).fetchone()
        if not linha or linha[0] is None:
            return
        c.execute(
            'INSERT INTO pontos_volta (mensagem, conversa, sessao, uuid, pasta, quando) VALUES (?, ?, ?, ?, ?, ?) '
            'ON CONFLICT(mensagem, sessao) DO UPDATE SET uuid = excluded.uuid, pasta = excluded.pasta',
            (linha[0], conversa, sessao, uuid, pasta, _agora()),
        )


def ponto_mudou(conversa: int, sessao: str) -> None:
    """O Claude mudou um arquivo na resposta de agora: o ponto dela tem o que voltar."""
    with _con() as c:
        c.execute(
            'UPDATE pontos_volta SET mudou = 1 WHERE conversa = ? AND sessao = ? AND mensagem = '
            '(SELECT MAX(mensagem) FROM pontos_volta WHERE conversa = ? AND sessao = ?)',
            (conversa, sessao, conversa, sessao),
        )


def pontos_desde(conversa: int, mensagem: int) -> list[dict]:
    """Os pontos com arquivo mudado da fala `mensagem` em diante, na ordem."""
    linhas = _con().execute(
        'SELECT mensagem, sessao, uuid, pasta FROM pontos_volta '
        'WHERE conversa = ? AND mensagem >= ? AND mudou = 1 ORDER BY mensagem',
        (conversa, mensagem),
    )
    return [{'mensagem': l[0], 'sessao': l[1], 'uuid': l[2], 'pasta': l[3]} for l in linhas]


def ultimo_ponto_mudado(conversa: int) -> int | None:
    """A última fala depois da qual o Claude mudou arquivo: dela pra trás,
    toda fala tem o que voltar."""
    linha = _con().execute(
        'SELECT MAX(mensagem) FROM pontos_volta WHERE conversa = ? AND mudou = 1', (conversa,)
    ).fetchone()
    return linha[0] if linha else None


def limpar_pontos(conversa: int, mensagem: int) -> None:
    """Os arquivos voltaram: desses pontos em diante não há mais o que voltar."""
    with _con() as c:
        c.execute('UPDATE pontos_volta SET mudou = 0 WHERE conversa = ? AND mensagem >= ?', (conversa, mensagem))
        c.execute('DELETE FROM copias_volta WHERE conversa = ? AND mensagem >= ?', (conversa, mensagem))
        c.execute('DELETE FROM operacoes_volta WHERE conversa = ? AND mensagem >= ?', (conversa, mensagem))


def guardar_copia(conversa: int, caminho: str, existia: bool, conteudo: bytes | None) -> None:
    """O arquivo antes de um cérebro pelo corpo mudar (editar.py), na fala de
    agora (a última da pessoa). Só a primeira de cada fala conta: é o "antes
    dela"; as mudanças seguintes na mesma fala não sobrescrevem."""
    with _con() as c:
        linha = c.execute(
            "SELECT MAX(id) FROM mensagens WHERE conversa = ? AND papel = 'pessoa'", (conversa,)
        ).fetchone()
        if not linha or linha[0] is None:
            return
        c.execute(
            'INSERT OR IGNORE INTO copias_volta (conversa, mensagem, caminho, existia, conteudo, quando) '
            'VALUES (?, ?, ?, ?, ?, ?)', (conversa, linha[0], caminho, int(existia), conteudo, _agora()))


def copias_desde(conversa: int, mensagem: int) -> list[dict]:
    """Cada arquivo que um cérebro pelo corpo mudou da fala `mensagem` em
    diante, como estava antes da primeira dessas mudanças."""
    linhas = _con().execute(
        'SELECT caminho, existia, conteudo FROM copias_volta WHERE conversa = ? AND mensagem >= ? '
        'ORDER BY mensagem, id', (conversa, mensagem))
    vistos: dict[str, dict] = {}
    for caminho, existia, conteudo in linhas:
        vistos.setdefault(caminho, {'caminho': caminho, 'existia': bool(existia), 'conteudo': conteudo})
    return list(vistos.values())


def primeira_copia(conversa: int, mensagem: int) -> int | None:
    linha = _con().execute('SELECT MIN(mensagem) FROM copias_volta WHERE conversa = ? AND mensagem >= ?',
                           (conversa, mensagem)).fetchone()
    return linha[0] if linha else None


def ultima_copia(conversa: int) -> int | None:
    linha = _con().execute('SELECT MAX(mensagem) FROM copias_volta WHERE conversa = ?', (conversa,)).fetchone()
    return linha[0] if linha else None


def guardar_operacao(conversa: int, tipo: str, origem: str, destino: str | None, extra: dict) -> None:
    """Um mover, copiar ou apagar (organizar.py) na fala de agora (a última da
    pessoa), pro voltar atrás desfazer."""
    with _con() as c:
        linha = c.execute(
            "SELECT MAX(id) FROM mensagens WHERE conversa = ? AND papel = 'pessoa'", (conversa,)
        ).fetchone()
        if not linha or linha[0] is None:
            return
        c.execute('INSERT INTO operacoes_volta (conversa, mensagem, tipo, origem, destino, extra, quando) '
                  'VALUES (?, ?, ?, ?, ?, ?, ?)',
                  (conversa, linha[0], tipo, origem, destino, json.dumps(extra, ensure_ascii=False), _agora()))


def operacoes_desde(conversa: int, mensagem: int) -> list[dict]:
    """O que foi movido, copiado ou apagado da fala `mensagem` em diante, da
    última pra primeira (a ordem de desfazer)."""
    linhas = _con().execute(
        'SELECT tipo, origem, destino, extra FROM operacoes_volta WHERE conversa = ? AND mensagem >= ? '
        'ORDER BY id DESC', (conversa, mensagem))
    return [{'tipo': t, 'origem': o, 'destino': d, 'extra': json.loads(e or '{}')} for t, o, d, e in linhas]


def primeira_operacao(conversa: int, mensagem: int) -> int | None:
    linha = _con().execute('SELECT MIN(mensagem) FROM operacoes_volta WHERE conversa = ? AND mensagem >= ?',
                           (conversa, mensagem)).fetchone()
    return linha[0] if linha else None


def ultima_operacao(conversa: int) -> int | None:
    linha = _con().execute('SELECT MAX(mensagem) FROM operacoes_volta WHERE conversa = ?', (conversa,)).fetchone()
    return linha[0] if linha else None


# — Tarefas agendadas ————————————————————————————————————————————————————————————
_COLUNAS_AG = 'id, nome, pedido, frequencia, hora, dia_semana, data, ativa, proxima, ultima, ultima_conversa, criada, cerebro, modelo'


def _agendada(l) -> dict:
    return {'id': l[0], 'nome': l[1], 'pedido': l[2], 'frequencia': l[3], 'hora': l[4], 'dia_semana': l[5],
            'data': l[6], 'ativa': bool(l[7]), 'proxima': l[8], 'ultima': l[9], 'ultima_conversa': l[10],
            'criada': l[11], 'cerebro': l[12], 'modelo': l[13]}


def agendadas() -> list[dict]:
    """Todas, a próxima a rodar primeiro (as desligadas no fim)."""
    linhas = _con().execute(
        f'SELECT {_COLUNAS_AG} FROM agendadas ORDER BY ativa DESC, proxima IS NULL, proxima, id'
    ).fetchall()
    return [_agendada(l) for l in linhas]


def agendada(id_: int) -> dict | None:
    l = _con().execute(f'SELECT {_COLUNAS_AG} FROM agendadas WHERE id = ?', (id_,)).fetchone()
    return _agendada(l) if l else None


def criar_agendada(nome: str, pedido: str, frequencia: str, hora: str, dia_semana: int | None,
                   data: str | None, proxima: str | None) -> dict:
    with _con() as c:
        id_ = c.execute(
            'INSERT INTO agendadas (nome, pedido, frequencia, hora, dia_semana, data, ativa, proxima, criada) '
            'VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?)',
            (nome, pedido, frequencia, hora, dia_semana, data, proxima, _agora()),
        ).lastrowid
    return agendada(id_)


def editar_agendada(id_: int, nome: str, pedido: str, frequencia: str, hora: str, dia_semana: int | None,
                    data: str | None, ativa: bool, proxima: str | None) -> dict | None:
    with _con() as c:
        n = c.execute(
            'UPDATE agendadas SET nome = ?, pedido = ?, frequencia = ?, hora = ?, dia_semana = ?, data = ?, '
            'ativa = ?, proxima = ? WHERE id = ?',
            (nome, pedido, frequencia, hora, dia_semana, data, int(ativa), proxima, id_),
        ).rowcount
    return agendada(id_) if n else None


def marcar_agendada(id_: int, proxima: str | None, ativa: bool, ultima: str | None = None,
                    ultima_conversa: int | None = None) -> None:
    with _con() as c:
        if ultima is not None:
            c.execute('UPDATE agendadas SET proxima = ?, ativa = ?, ultima = ?, ultima_conversa = ? WHERE id = ?',
                      (proxima, int(ativa), ultima, ultima_conversa, id_))
        else:
            c.execute('UPDATE agendadas SET proxima = ?, ativa = ? WHERE id = ?', (proxima, int(ativa), id_))


def quem_faz_a_agendada(id_: int, cerebro: str | None, modelo: str | None) -> None:
    with _con() as c:
        c.execute('UPDATE agendadas SET cerebro = ?, modelo = ? WHERE id = ?', (cerebro, modelo if cerebro else None, id_))


def quem_respondeu(conversa: int) -> str | None:
    """O cérebro da primeira resposta: na conversa de uma tarefa agendada, quem fez a tarefa."""
    l = _con().execute("SELECT cerebro FROM mensagens WHERE conversa = ? AND papel = 'solis' ORDER BY id LIMIT 1", (conversa,)).fetchone()
    return l[0] if l else None


# — As ordens permanentes (ordens.py) ——————————————————————————————————————————————————————————————
_ORDEM = 'SELECT o.agendada, o.projeto, o.pronta_quando, o.so_em, o.sozinha, (SELECT MAX(entrega) FROM entregas_ordem WHERE agendada = o.agendada) AS ultima FROM ordens o '


def ordem(agendada_: int) -> dict | None:
    l = _con().execute(_ORDEM + 'WHERE o.agendada = ?', (agendada_,)).fetchone()
    return {**dict(l), 'sozinha': bool(l['sozinha'])} if l else None


def por_ordem(agendada_: int, projeto_: int | None, pronta_quando: str, so_em: str, sozinha: bool) -> None:
    """A tarefa passa a ser do projeto; sem projeto, volta a ser uma tarefa comum."""
    with _con() as c:
        if projeto_ is None:
            c.execute('DELETE FROM ordens WHERE agendada = ?', (agendada_,))
        else:
            c.execute('INSERT INTO ordens (agendada, projeto, pronta_quando, so_em, sozinha) VALUES (?, ?, ?, ?, ?) ON CONFLICT (agendada) DO UPDATE SET '
                      'projeto = excluded.projeto, pronta_quando = excluded.pronta_quando, so_em = excluded.so_em, sozinha = excluded.sozinha',
                      (agendada_, projeto_, pronta_quando, so_em, int(sozinha)))


def ligar_a_ordem(entrega_: int, agendada_: int) -> None:
    with _con() as c:
        c.execute('INSERT OR REPLACE INTO entregas_ordem (entrega, agendada) VALUES (?, ?)', (entrega_, agendada_))


def ordem_da_entrega(entrega_: int) -> dict | None:
    """A ordem de que ela nasceu, com o fim que teve e o nome. Apagada a ordem, ela vira uma entrega como as outras."""
    l = _con().execute('SELECT o.*, x.fim, a.nome FROM entregas_ordem x JOIN ordens o ON o.agendada = x.agendada JOIN agendadas a ON a.id = o.agendada WHERE x.entrega = ?',
                       (entrega_,)).fetchone()
    return {**dict(l), 'sozinha': bool(l['sozinha'])} if l else None


def fim_da_ordem(entrega_: int, fim: str) -> None:
    with _con() as c:
        c.execute('UPDATE entregas_ordem SET fim = ? WHERE entrega = ?', (fim, entrega_))


def ordens_entre(desde: str, ate: str) -> list[dict]:
    """As que fecharam sozinhas entre dois horários (UTC)."""
    return [dict(l) for l in _con().execute(
        "SELECT e.titulo, p.nome AS projeto, x.fim FROM entregas_ordem x JOIN entregas e ON e.id = x.entrega JOIN projetos p ON p.id = e.projeto "
        "WHERE x.fim != '' AND e.atualizada > ? AND e.atualizada <= ? ORDER BY e.id", (desde, ate))]


def apagar_agendada(id_: int) -> bool:
    with _con() as c:
        return c.execute('DELETE FROM agendadas WHERE id = ?', (id_,)).rowcount > 0


# — Agentes (agentes.py) —————————————————————————————————————————————————————————
def agentes() -> list[dict]:
    return [{**dict(l), 'chefe': bool(l['chefe']), 'so_olha': bool(l['so_olha'])} for l in _con().execute(
        'SELECT id, nome, cargo, instrucoes, cerebro, chefe, equipe, EXISTS (SELECT 1 FROM agentes_que_olham WHERE agente = agentes.id) so_olha '
        'FROM agentes ORDER BY chefe DESC, id')]


def agente(id_: int) -> dict | None:
    return next((a for a in agentes() if a['id'] == id_), None)


def criar_agente(nome: str, cargo: str, instrucoes: str, cerebro: str | None = None, equipe: str = 'solis', so_olha: bool = False) -> dict:
    with _con() as c:
        id_ = c.execute('INSERT INTO agentes (nome, cargo, instrucoes, cerebro, equipe) VALUES (?, ?, ?, ?, ?)',
                        (nome, cargo, instrucoes, cerebro, equipe)).lastrowid
        _so_olha(c, id_, so_olha)
    return agente(id_)


def _so_olha(c, id_: int, sim: bool) -> None:
    c.execute('INSERT OR IGNORE INTO agentes_que_olham (agente) VALUES (?)' if sim else 'DELETE FROM agentes_que_olham WHERE agente = ?', (id_,))


def mudar_agente(id_: int, nome: str, cargo: str, instrucoes: str, cerebro: str | None, equipe: str = 'solis', so_olha: bool = False) -> dict | None:
    with _con() as c:
        c.execute('UPDATE agentes SET nome = ?, cargo = ?, instrucoes = ?, cerebro = ?, equipe = ? WHERE id = ?',
                  (nome, cargo, instrucoes, cerebro, equipe, id_))
        _so_olha(c, id_, so_olha)
    return agente(id_)


def apagar_agente(id_: int) -> bool:
    """O agente e o histórico dele. As conversas ficam (e as que ele fez a pedido
    de outra passam a aparecer nos Recentes); as tarefas agendadas dele param,
    em vez de rodar com outro."""
    with _con() as c:
        c.execute('UPDATE agendadas SET ativa = 0 WHERE id IN (SELECT agendada FROM agendada_agente WHERE agente = ?)',
                  (id_,))
        # A base dele volta a ser de todos: o livro não some com o agente.
        c.execute('DELETE FROM bases WHERE dono = ?', (f'a{id_}',))
        return c.execute('DELETE FROM agentes WHERE id = ?', (id_,)).rowcount > 0


def abrir_vez(agente_: int, conversa: int, de: int | None) -> int:
    """A vez dele nesta conversa. A entrega volta à mesma conversa a cada tentativa: a vez reabre."""
    with _con() as c:
        if l := c.execute('SELECT id FROM vezes WHERE conversa = ?', (conversa,)).fetchone():
            c.execute('UPDATE vezes SET agente = ?, fim = NULL, estado = NULL WHERE id = ?', (agente_, l[0]))
            return l[0]
        return c.execute('INSERT INTO vezes (agente, conversa, de, inicio) VALUES (?, ?, ?, ?)',
                         (agente_, conversa, de, _agora())).lastrowid


def fechar_vez(id_: int, estado: str) -> None:
    with _con() as c:
        c.execute('UPDATE vezes SET fim = ?, estado = ? WHERE id = ?', (_agora(), estado, id_))


def vezes(agente_: int, limite: int = 30) -> list[dict]:
    """As vezes em que ele trabalhou, da mais nova pra mais velha, com o pedido
    (a primeira fala da conversa; a privada, só com o cofre) e quem respondeu."""
    return [{**dict(l), 'pedido': _titulo(cofre.abrir(l['pedido']) or '')} for l in _con().execute(
        'SELECT v.id, v.conversa, v.de, v.inicio, v.fim, v.estado, '
        "(SELECT texto FROM mensagens m WHERE m.conversa = v.conversa AND m.papel = 'pessoa' ORDER BY m.id LIMIT 1) AS pedido, "
        "(SELECT cerebro FROM mensagens m WHERE m.conversa = v.conversa AND m.papel = 'solis' ORDER BY m.id LIMIT 1) AS cerebro "
        'FROM vezes v WHERE v.agente = ? ORDER BY v.id DESC LIMIT ?', (agente_, limite))]


def vezes_entre(desde: str, ate: str) -> list[dict]:
    """De todos os agentes, o que terminou no intervalo ou ainda está aberto (diario.py). O pedido privado não sai."""
    saida = []
    for l in _con().execute(
            "SELECT v.id, v.agente, v.conversa, v.inicio, v.fim, v.estado, (SELECT texto FROM mensagens m WHERE m.conversa = v.conversa AND m.papel = 'pessoa' "
            'ORDER BY m.id LIMIT 1) AS pedido, EXISTS (SELECT 1 FROM mensagens m WHERE m.conversa = v.conversa AND m.privada = 1) AS privada '
            'FROM vezes v WHERE (v.fim > ? AND v.fim <= ?) OR v.fim IS NULL ORDER BY v.id', (desde, ate)):
        saida.append({**dict(l), 'privada': bool(l['privada']), 'pedido': '' if l['privada'] else _titulo(l['pedido'] or '')})
    return saida


def fechar_vezes_abertas() -> list[str]:
    """Na subida do servidor nada está rodando: o que ficou aberto parou no meio. Devolve de quem era o que não volta sozinho (missoes.py)."""
    with _con() as c:
        nomes = [l[0] for l in c.execute('SELECT DISTINCT a.nome FROM vezes v JOIN agentes a ON a.id = v.agente WHERE v.fim IS NULL AND v.conversa NOT IN (SELECT conversa FROM missoes)')]
        c.execute("UPDATE vezes SET fim = ?, estado = 'falhou' WHERE fim IS NULL", (_agora(),))
    return nomes


def conversas_entre(desde: str, ate: str) -> list[dict]:
    """As conversas em que o Solis respondeu a ele no intervalo: o título e quantas vezes. Fora: a dos agentes, a das tarefas
    agendadas e a das automações, que o resumo conta à parte."""
    return [{'id': l['id'], 'respostas': l['n'], 'privada': bool(l['privada']),
             'titulo': '' if l['privada'] else l['titulo'] or _titulo(l['primeira'] or '')} for l in _con().execute(
        "SELECT c.id, c.titulo, COUNT(*) AS n, (SELECT texto FROM mensagens p WHERE p.conversa = c.id AND p.papel = 'pessoa' ORDER BY p.id LIMIT 1) AS primeira, "
        'EXISTS (SELECT 1 FROM mensagens x WHERE x.conversa = c.id AND x.privada = 1) AS privada FROM conversas c JOIN mensagens m ON m.conversa = c.id '
        "WHERE m.papel = 'solis' AND m.criada > ? AND m.criada <= ? AND c.origem = 'solis' "
        "AND EXISTS (SELECT 1 FROM mensagens p WHERE p.conversa = c.id AND p.papel = 'pessoa') "
        'AND c.id NOT IN (SELECT conversa FROM vezes) AND c.id NOT IN (SELECT conversa FROM automacao_vezes WHERE conversa IS NOT NULL) '
        'AND c.id NOT IN (SELECT ultima_conversa FROM agendadas WHERE ultima_conversa IS NOT NULL) AND COALESCE(c.titulo, \'\') NOT IN (SELECT nome FROM agendadas) '
        'GROUP BY c.id ORDER BY MAX(m.id) DESC', (desde, ate))]


def automacoes_entre(desde: str, ate: str) -> list[dict]:
    return [dict(l) for l in _con().execute(
        'SELECT a.nome, SUM(v.ok) AS certas, SUM(1 - v.ok) AS erradas, '
        '(SELECT resultado FROM automacao_vezes u WHERE u.automacao = a.id AND u.ok = 0 ORDER BY u.id DESC LIMIT 1) AS motivo '
        'FROM automacao_vezes v JOIN automacoes a ON a.id = v.automacao WHERE v.quando > ? AND v.quando <= ? GROUP BY a.id', (desde, ate))]


def mesas_entre(desde: str, ate: str) -> list[dict]:
    return [_mesa(l) for l in _con().execute('SELECT * FROM mesas WHERE criada > ? AND criada <= ? ORDER BY id', (desde, ate))]


# — o que um agente faz no fundo e ainda não acabou (missoes.py) ———————————————————————————
def abrir_missao(conversa: int, extra: dict) -> None:
    with _con() as c:
        c.execute('INSERT OR IGNORE INTO missoes (conversa, extra) VALUES (?, ?)', (conversa, json.dumps(extra, ensure_ascii=False)))


def missoes() -> list[dict]:
    return [{**dict(l), 'extra': json.loads(l['extra'])} for l in _con().execute('SELECT * FROM missoes ORDER BY conversa')]


def missao(conversa: int) -> dict | None:
    return next((m for m in missoes() if m['conversa'] == conversa), None)


def adiar_missao(conversa: int, volta: float, motivo: str) -> None:
    with _con() as c:
        c.execute('UPDATE missoes SET volta = ?, motivo = ?, voltas = voltas + 1 WHERE conversa = ?', (volta, motivo, conversa))
        c.execute("UPDATE vezes SET fim = ?, estado = 'volta' WHERE conversa = ?", (_agora(), conversa))


def soltar_missao(conversa: int) -> None:
    with _con() as c:
        c.execute('UPDATE missoes SET volta = NULL WHERE conversa = ?', (conversa,))


def fechar_missao(conversa: int, estado: str | None = None) -> bool:
    """`estado`: o que fica na vez, quando ele desiste de uma que ia voltar."""
    with _con() as c:
        foi = c.execute('DELETE FROM missoes WHERE conversa = ?', (conversa,)).rowcount > 0
        if foi and estado:
            c.execute('UPDATE vezes SET estado = ? WHERE conversa = ?', (estado, conversa))
    return foi


def vezes_de(conversa: int) -> list[dict]:
    """Os agentes que esta conversa chamou, na ordem."""
    return [dict(l) for l in _con().execute('SELECT v.conversa, v.estado, a.nome, a.cargo FROM vezes v JOIN agentes a ON a.id = v.agente WHERE v.de = ? ORDER BY v.id', (conversa,))]


def vez_da_conversa(conversa: int) -> dict | None:
    l = _con().execute('SELECT id, agente, de FROM vezes WHERE conversa = ?', (conversa,)).fetchone()
    return dict(l) if l else None


def chamadas_de(conversa: int) -> int:
    return _con().execute('SELECT COUNT(*) FROM vezes WHERE de = ?', (conversa,)).fetchone()[0]


def agente_da_agendada(agendada_: int) -> dict | None:
    l = _con().execute('SELECT agente FROM agendada_agente WHERE agendada = ?', (agendada_,)).fetchone()
    return agente(l[0]) if l else None


def dar_agendada(agendada_: int, agente_: int | None) -> None:
    with _con() as c:
        c.execute('DELETE FROM agendada_agente WHERE agendada = ?', (agendada_,))
        if agente_ is not None:
            c.execute('INSERT INTO agendada_agente (agendada, agente) VALUES (?, ?)', (agendada_, agente_))


def acoes(limite: int = 50) -> list[dict]:
    """O registro, do mais novo pro mais antigo."""
    linhas = _con().execute(
        'SELECT id, quando, conversa, ferramenta, argumentos, resultado, ok FROM acoes ORDER BY id DESC LIMIT ?',
        (limite,),
    ).fetchall()
    return [
        {'id': l[0], 'quando': l[1], 'conversa': l[2], 'ferramenta': l[3], 'argumentos': json.loads(l[4]),
         'resultado': l[5], 'ok': bool(l[6])}
        for l in linhas
    ]


def escaneado_pendente() -> dict | None:
    """O documento mais antigo com página esperando o OCR: id, as páginas que
    faltam e o PDF original. None se a fila está vazia. Um original que não abre
    (banco copiado de outra conta do Windows) sai da fila — senão ficaria nela
    pra sempre."""
    for l in _con().execute('SELECT id, faltam, original FROM documentos WHERE faltam IS NOT NULL ORDER BY id').fetchall():
        try:
            original = base64.b64decode(cofre.abrir(l['original']) or '', validate=True)
        except (binascii.Error, ValueError):
            original = b''
        if not original:
            with _con() as c:
                c.execute('UPDATE documentos SET faltam = NULL, original = NULL WHERE id = ?', (l['id'],))
            continue
        return {'id': l['id'], 'faltam': json.loads(l['faltam']), 'original': original}
    return None


def guardar_pagina_lida(documento: int, pagina: int, textos: list[str]) -> bool:
    """Os trechos de uma página lida pelo OCR, e a página sai da fila; com a
    última, o original é apagado. Sela conforme o documento é privado AGORA (pode
    ter mudado durante a leitura). False se o documento foi removido."""
    l = _con().execute('SELECT privado, faltam FROM documentos WHERE id = ?', (documento,)).fetchone()
    if l is None or l['faltam'] is None:
        return False
    faltam = [p for p in json.loads(l['faltam']) if p != pagina]
    selar = cofre.selar if l['privado'] else (lambda t: t)
    proxima = _con().execute('SELECT COALESCE(MAX(ordem) + 1, 0) FROM trechos WHERE documento = ?', (documento,)).fetchone()[0]
    with _con() as c:
        c.executemany(
            'INSERT INTO trechos (documento, ordem, pagina, texto) VALUES (?, ?, ?, ?)',
            [(documento, proxima + i, pagina, selar(t)) for i, t in enumerate(textos)],
        )
        if faltam:
            c.execute('UPDATE documentos SET faltam = ? WHERE id = ?', (json.dumps(faltam), documento))
        else:
            c.execute('UPDATE documentos SET faltam = NULL, original = NULL WHERE id = ?', (documento,))
    return True


def mensagens_pra_buscar(conversa: int, desde: int) -> dict[int, str]:
    """O texto de tudo que já foi dito, menos o que da conversa aberta já vai inteiro no pedido (depois de `desde`)."""
    return {l['id']: cofre.abrir(l['texto']) for l in _con().execute(
        "SELECT id, texto FROM mensagens WHERE texto != '' AND NOT (conversa = ? AND id > ?)", (conversa, desde))}


def trechos_pra_buscar() -> dict[int, str]:
    return {l['id']: cofre.abrir(l['texto']) for l in _con().execute('SELECT id, texto FROM trechos')}


def trechos_sem_vetor(limite: int) -> list[dict]:
    linhas = _con().execute('SELECT id, texto FROM trechos WHERE vetor IS NULL ORDER BY id LIMIT ?', (limite,))
    return [{'id': l['id'], 'texto': cofre.abrir(l['texto'])} for l in linhas]


def guardar_vetores_trechos(pares: list[tuple[int, bytes]]) -> None:
    with _con() as c:
        c.executemany('UPDATE trechos SET vetor = ? WHERE id = ?', [(v, i) for i, v in pares])


def vetores_por_documento() -> list[tuple[int, bytes]]:
    return [(l['documento'], l['vetor']) for l in _con().execute('SELECT documento, vetor FROM trechos WHERE vetor IS NOT NULL')]


def vetores_trechos() -> list[tuple[int, bytes]]:
    return [(l['id'], l['vetor']) for l in _con().execute('SELECT id, vetor FROM trechos WHERE vetor IS NOT NULL')]


def trechos_por_id(ids: list[int]) -> list[dict]:
    if not ids:
        return []
    marcas = ','.join('?' * len(ids))
    linhas = _con().execute(
        f'SELECT t.id, t.documento, t.pagina, t.texto, d.nome, d.tipo, d.privado, d.url, k.titulos '
        f'FROM trechos t JOIN documentos d ON d.id = t.documento LEFT JOIN capitulos k ON k.documento = d.id WHERE t.id IN ({marcas})',
        ids,
    )
    return [
        {**dict(l), 'texto': cofre.abrir(l['texto']), 'nome': cofre.abrir(l['nome']), 'url': cofre.abrir(l['url']),
         'privado': bool(l['privado']), 'capitulos': _capitulos(l)}
        for l in linhas
    ]


def documento_do_trecho(ids: list[int] | None) -> dict[int, int]:
    """De cada trecho, o documento. Sem `ids`, de todos."""
    if ids is None:
        return {l['id']: l['documento'] for l in _con().execute('SELECT id, documento FROM trechos')}
    return {l['id']: l['documento'] for l in _con().execute(
        f'SELECT id, documento FROM trechos WHERE id IN ({",".join("?" * len(ids))})', ids)} if ids else {}


def trechos_da_fonte(documento: int, da_pagina: int | None = None) -> list[dict]:
    """O texto de um documento, na ordem. `da_pagina`: desta em diante."""
    linhas = _con().execute('SELECT pagina, texto FROM trechos WHERE documento = ? AND (? IS NULL OR pagina >= ?) '
                            'ORDER BY pagina, ordem LIMIT 60', (documento, da_pagina, da_pagina))
    return [{'pagina': l['pagina'], 'texto': cofre.abrir(l['texto'])} for l in linhas]


def tem_vetores() -> bool:
    c = _con()
    return bool(
        c.execute('SELECT 1 FROM vetores LIMIT 1').fetchone()
        or c.execute('SELECT 1 FROM trechos WHERE vetor IS NOT NULL LIMIT 1').fetchone()
    )


def apagar_vetores() -> None:
    """Todos os vetores, de memória, mensagem e trecho — pra serem refeitos por
    outro modelo de embeddings. Nenhum texto é tocado."""
    with _con() as c:
        c.execute('DELETE FROM vetores')
        c.execute('UPDATE trechos SET vetor = NULL')


# — o consumo (consumo.py) ————————————————————————————————————————————————————
def anotar_consumo(cerebro: str, modelo: str, funcao: str, conversa: int | None, agente: int | None,
                   entrada: int | None, saida: int | None, cache: int | None, usd: float | None) -> None:
    with _con() as c:
        c.execute('INSERT INTO consumo (quando, cerebro, modelo, funcao, conversa, agente, entrada, saida, cache, usd) '
                  'VALUES (?, ?, ?, ?, (SELECT id FROM conversas WHERE id = ?), (SELECT id FROM agentes WHERE id = ?), '
                  '?, ?, ?, ?)', (_agora(), cerebro, modelo, funcao, conversa, agente, entrada, saida, cache, usd))


def consumo_desde(desde: str) -> list[dict]:
    return [dict(l) for l in _con().execute('SELECT * FROM consumo WHERE quando >= ? ORDER BY id', (desde,))]


def esforco_da_conversa(conversa: int) -> dict:
    """{'tokens', 'pedidos', 'segundos'}: o que esta conversa gastou, com quem conferiu, e quanto tempo quem respondeu trabalhou nela."""
    l = _con().execute('SELECT COALESCE(SUM(entrada), 0) + COALESCE(SUM(saida), 0) AS tokens, COUNT(*) AS pedidos FROM consumo WHERE conversa = ?', (conversa,)).fetchone()
    fins = [next((x for x in e if x.get('etapa') == 'fim'), e[-1]) for m in mensagens(conversa) if m['papel'] == 'solis' and (e := m['etapas'])]
    return {**dict(l), 'segundos': round(sum(x.get('t') or 0 for x in fins))}


def consumo_por_conversa(agente: int, ultimas: int = 10) -> list[dict]:
    """O gasto de cada uma das últimas vezes de um agente (uma vez = uma conversa)."""
    return [dict(l) for l in _con().execute(
        'SELECT conversa, SUM(entrada) entrada, SUM(saida) saida FROM consumo WHERE agente = ? AND conversa IS NOT NULL '
        'GROUP BY conversa HAVING SUM(entrada) IS NOT NULL ORDER BY MAX(id) DESC LIMIT ?', (agente, ultimas))]


def guardar_limite(cerebro: str, modelo: str, dados: str) -> None:
    with _con() as c:
        c.execute('INSERT OR REPLACE INTO consumo_limites VALUES (?, ?, ?, ?)', (cerebro, modelo, _agora(), dados))


def limites_guardados() -> list[dict]:
    return [dict(l) for l in _con().execute('SELECT * FROM consumo_limites ORDER BY quando DESC')]


def total_da_sessao(sessao: str) -> dict | None:
    l = _con().execute('SELECT total FROM consumo_sessoes WHERE sessao = ?', (sessao,)).fetchone()
    return json.loads(l[0]) if l else None


def guardar_total_da_sessao(sessao: str, total: str) -> None:
    with _con() as c:
        c.execute('INSERT OR REPLACE INTO consumo_sessoes VALUES (?, ?)', (sessao, total))


# — as notas laterais (notas.py) ——————————————————————————————————————————————
def guardar_nota(chave: str, quem: str, texto: str) -> bool:
    """True se é nova. A que já existe fica como está, vista ou não."""
    with _con() as c:
        return c.execute('INSERT OR IGNORE INTO notas (chave, quem, texto, criada) VALUES (?, ?, ?, ?)',
                         (chave, quem, texto, _agora())).rowcount > 0


def notas_novas() -> list[dict]:
    return [dict(l) for l in _con().execute('SELECT id, chave, quem, texto, criada FROM notas WHERE vista IS NULL ORDER BY id DESC')]


def nota(id_: int) -> dict | None:
    l = _con().execute('SELECT id, chave, quem, texto, criada FROM notas WHERE id = ?', (id_,)).fetchone()
    return dict(l) if l else None


def ver_nota(id_: int | None = None) -> int:
    """Marca uma como vista (ou todas)."""
    with _con() as c:
        return c.execute('UPDATE notas SET vista = ? WHERE vista IS NULL AND (? IS NULL OR id = ?)',
                         (_agora(), id_, id_)).rowcount


# — A mesa: o Conselho e a Arena (mesa.py) —————————————————————————————————————————
def _mesa(l) -> dict:
    return {**dict(l), 'dados': json.loads(l['dados'])}


def abrir_mesa(tipo: str, pedido: str, dados: dict) -> dict:
    with _con() as c:
        id_ = c.execute('INSERT INTO mesas (tipo, pedido, estado, dados, criada) VALUES (?, ?, ?, ?, ?)',
                        (tipo, pedido, 'rodando', json.dumps(dados, ensure_ascii=False), _agora())).lastrowid
    return mesa(id_)


def guardar_mesa(id_: int, estado: str, dados: dict) -> None:
    with _con() as c:
        c.execute('UPDATE mesas SET estado = ?, dados = ? WHERE id = ?', (estado, json.dumps(dados, ensure_ascii=False), id_))


def mesa(id_: int) -> dict | None:
    l = _con().execute('SELECT * FROM mesas WHERE id = ?', (id_,)).fetchone()
    return _mesa(l) if l else None


def mesas(tipo: str, limite: int = 200) -> list[dict]:
    return [_mesa(l) for l in _con().execute('SELECT * FROM mesas WHERE tipo = ? ORDER BY id DESC LIMIT ?', (tipo, limite))]


def apagar_mesa(id_: int) -> bool:
    with _con() as c:
        return c.execute('DELETE FROM mesas WHERE id = ?', (id_,)).rowcount > 0


# — O caderno do projeto (caderno.py) ——————————————————————————————————————————————
def caderno(pasta: str, limite: int = 30) -> list[dict]:
    """As entradas fechadas, da mais nova pra mais velha."""
    return [{**dict(l), 'arquivos': json.loads(l['arquivos']), 'fora': json.loads(l['fora'])} for l in _con().execute(
        "SELECT * FROM caderno WHERE pasta = ? AND estado != 'aberta' ORDER BY id DESC LIMIT ?", (pasta, limite))]


def ultima_do_caderno(pasta: str) -> int:
    return _con().execute('SELECT COALESCE(MAX(id), 0) FROM caderno WHERE pasta = ?', (pasta,)).fetchone()[0]


def nota_aberta_do_caderno(pasta: str, conversa: int) -> int | None:
    l = _con().execute("SELECT id FROM caderno WHERE pasta = ? AND conversa = ? AND estado = 'aberta' ORDER BY id DESC",
                       (pasta, conversa)).fetchone()
    return l[0] if l else None


def anotar_no_caderno(pasta: str, conversa: int, campos: dict) -> None:
    """A IA pode anotar mais de uma vez na mesma resposta: fica tudo numa entrada."""
    aberta = nota_aberta_do_caderno(pasta, conversa)
    with _con() as c:
        if aberta is None:
            aberta = c.execute('INSERT INTO caderno (pasta, conversa, quando) VALUES (?, ?, ?)',
                               (pasta, conversa, _agora())).lastrowid
        for k in ('feito', 'por_que', 'falta'):
            if campos.get(k):
                c.execute(f"UPDATE caderno SET {k} = TRIM({k} || ' ' || ?) WHERE id = ?", (campos[k], aberta))


def fechar_no_caderno(pasta: str, conversa: int, aberta: int | None, d: dict) -> int:
    with _con() as c:
        if aberta is None:
            aberta = c.execute('INSERT INTO caderno (pasta, conversa, quando) VALUES (?, ?, ?)',
                               (pasta, conversa, _agora())).lastrowid
        c.execute('UPDATE caderno SET cerebro = ?, agente = ?, estado = ?, pedido = ?, resumo = ?, arquivos = ?, fora = ?, '
                  'quando = ? WHERE id = ?',
                  (d['cerebro'], d['agente'], d['estado'], d['pedido'], d['resumo'], json.dumps(d['arquivos'], ensure_ascii=False),
                   json.dumps(d['fora'], ensure_ascii=False), _agora(), aberta))
    return aberta


def apagar_do_caderno(id_: int) -> bool:
    with _con() as c:
        return c.execute('DELETE FROM caderno WHERE id = ?', (id_,)).rowcount > 0


def caderno_do_projeto(pasta: str) -> dict:
    l = _con().execute('SELECT plano, partes, atualizado FROM caderno_projeto WHERE pasta = ?', (pasta,)).fetchone()
    return {'plano': l['plano'], 'partes': json.loads(l['partes']), 'atualizado': l['atualizado']} if l else {
        'plano': '', 'partes': [], 'atualizado': ''}


def guardar_caderno_do_projeto(pasta: str, plano: str | None = None, partes: list | None = None) -> dict:
    antes = caderno_do_projeto(pasta)
    with _con() as c:
        c.execute('INSERT INTO caderno_projeto (pasta, plano, partes, atualizado) VALUES (?, ?, ?, ?) ON CONFLICT (pasta) DO UPDATE '
                  'SET plano = excluded.plano, partes = excluded.partes, atualizado = excluded.atualizado',
                  (pasta, antes['plano'] if plano is None else plano,
                   json.dumps(antes['partes'] if partes is None else partes, ensure_ascii=False),
                   datetime.now(timezone.utc).isoformat(timespec='microseconds')))
    return caderno_do_projeto(pasta)


# — As provas do Argos (provas.py) ———————————————————————————————————————————————————————
def nova_rodada(linhas: list[tuple]) -> int:
    """(cérebro, modelo, tipo, semente) de cada prova, na ordem em que saem."""
    with _con() as c:
        rodada = c.execute('SELECT COALESCE(MAX(rodada), 0) + 1 FROM provas').fetchone()[0]
        c.executemany('INSERT INTO provas (rodada, cerebro, modelo, tipo, semente) VALUES (?, ?, ?, ?, ?)', [(rodada, *l) for l in linhas])
    return rodada


def provas_na_fila() -> list[dict]:
    return [dict(l) for l in _con().execute("SELECT * FROM provas WHERE estado = 'fila' ORDER BY id")]


def guardar_prova(id_: int, estado: str, **campos) -> None:
    campos = {'estado': estado, 'quando': datetime.now(timezone.utc).isoformat(timespec='seconds'), **campos}
    with _con() as c:
        c.execute(f'UPDATE provas SET {", ".join(f"{k} = ?" for k in campos)} WHERE id = ?', (*campos.values(), id_))


def provas_feitas() -> list[dict]:
    return [dict(l) for l in _con().execute("SELECT * FROM provas WHERE estado IN ('certa', 'errada') ORDER BY id")]


def provas_desde(desde: str) -> dict[str, int]:
    """{'cérebro|modelo': quantas saíram desde então}, com as que falharam (também gastaram um pedido)."""
    return {f'{l[0]}|{l[1]}': l[2] for l in _con().execute(
        'SELECT cerebro, modelo, COUNT(*) FROM provas WHERE quando >= ? GROUP BY cerebro, modelo', (desde,))}


def ultima_rodada() -> dict | None:
    l = _con().execute("SELECT rodada, COUNT(*) total, SUM(estado = 'fila') na_fila, SUM(estado = 'falhou') falharam, MAX(quando) quando FROM provas "
                       'WHERE rodada = (SELECT MAX(rodada) FROM provas)').fetchone()
    return dict(l) if l and l['total'] else None


def limpar_fila_de_provas() -> int:
    with _con() as c:
        return c.execute("DELETE FROM provas WHERE estado = 'fila'").rowcount
