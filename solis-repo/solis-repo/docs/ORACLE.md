# O Solis na Oracle, passo a passo

Pra pôr o Solis na máquina grátis da Oracle, sem abrir terminal. Escrito em 31/12/2026, **antes de alguém ter feito**: o instalador foi testado num Ubuntu limpo do GitHub
(Intel e ARM), mas nenhuma máquina da Oracle rodou isto ainda, e a documentação dela não abriu de onde escrevi. Botão com outro nome: parar e perguntar.

Nenhuma senha ou chave daqui vai pro repositório nem pra conversa com o Claude.

## 1. As contas (uma vez)

1. **Tailscale** (grátis no uso pessoal), em https://login.tailscale.com. É ela que dá o endereço com https, visível só pros aparelhos dele.
   - Instalar no PC e no celular, com a mesma conta.
   - Na página **DNS**: ligar **MagicDNS** e, embaixo, **HTTPS Certificates**. Sem isso o endereço não sai.
   - Em **Settings → Keys → Generate auth key**: deixar *Reusable* e *Ephemeral* **desligados**. Copiar a chave (`tskey-auth-…`): ela serve uma vez só.
2. **Oracle Cloud**, em https://cloud.oracle.com. Pede cartão pra conferir quem é. A **região** não muda depois: São Paulo ou Vinhedo.
   - Ligar a verificação em duas etapas: o texto do passo 2, com a senha do Solis, fica legível pra quem entrar nesta conta.
   - Ficar no **Always Free**. Se ela oferecer "Upgrade" pra conta paga, não aceitar sem conversar antes.
3. **Uma senha pro Solis**, com 24 letras ou mais, criada e guardada no gerenciador de senhas. Ela abre o Solis **e as cópias de segurança**: sem ela, uma cópia não serve pra nada.
   Só letras, números e hífen, pra colar sem surpresa.

## 2. A máquina

**Compute → Instances → Create instance**:

- **Image:** Canonical Ubuntu 24.04, a versão **aarch64** (a de ARM);
- **Shape:** Ampere, `VM.Standard.A1.Flex`, com **1 OCPU e 2 GB**, e a etiqueta *Always Free-eligible*. Pegar mais "porque é grátis" atrapalha: a Oracle recolhe a
  máquina que passa 7 dias abaixo de 20% de tudo, memória incluída, e com 2 GB o Solis passa dessa linha só de estar ligado. Se apertar, dá pra aumentar depois;
- **Rede:** a sugerida, com endereço público. Não abrir porta nenhuma: o Solis não precisa;
- **SSH keys:** baixar a chave particular e guardar. É a porta dos fundos, se algo der errado;
- **Advanced options → Management → cloud-init script → colar**, trocando as duas linhas do meio:

```bash
#!/bin/bash
export SOLIS_SENHA='a-senha-de-24-letras-ou-mais'
export SOLIS_TAILSCALE='tskey-auth-...'
curl -fsSL https://raw.githubusercontent.com/MathHenriq/Solis/main/solis-repo/solis-repo/backend/instalar_servidor.sh | bash
```

"Out of host capacity" é falta de máquina na região, não erro dele: tentar outro *availability domain*, ou noutra hora.

## 3. Conferir

- Em https://login.tailscale.com, a máquina **solis** aparece quando a instalação termina. Nos três pontinhos dela, **Disable key expiry**: sem isso ela sai da rede sozinha em
  alguns meses, e o Solis some.
- O endereço é `https://solis.<nome-da-rede>.ts.net`. No celular, abrir, colar a senha e "Adicionar à tela de início".
- Não apareceu? O que aconteceu está em `/var/log/cloud-init-output.log`, dentro da máquina (pela chave SSH).

## 4. Levar tudo

No PC, em **Configurações → Celular e servidor**: o endereço, a senha, **Guardar**, e depois **Levar tudo pra nuvem**. O app do PC passa a abrir o Solis de lá.
O banco do PC fica guardado, parado, e "Voltar a morar neste PC" desfaz.

## 5. O Claude e o Codex com a cota da assinatura

Em **Configurações → Cérebros**, já com o Solis na nuvem:

- **Claude:** no PC, rodar `claude setup-token`, autorizar no navegador, e colar o token em "Colar token". Vale um ano.
- **Codex:** "Entrar na conta" mostra um link e um código de 15 minutos. Se o site recusar, ligar o login por código nas configurações de segurança do ChatGPT.

## Se a Oracle encerrar a conta

O app do PC guarda uma cópia trancada por dia (as 7 últimas). Numa máquina nova, de qualquer empresa, o mesmo texto do passo 2, e "Restaurar a cópia na nuvem".
