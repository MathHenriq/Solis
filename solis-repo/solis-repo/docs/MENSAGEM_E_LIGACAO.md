# O Solis mandar mensagem e ligar

Pesquisa de 31/12/2026, a pedido do Matheus: **mensagem** pro resumo do dia (o que o Solis e cada agente fizeram) e **ligação** só quando
algo cai, dá errado ou precisa dele na hora. Pra frente, um chatbot com o RAG do Solis, que conversa com outras pessoas.

Lido por busca: as páginas da Meta e da Twilio não abrem na nuvem, então os números vêm do que a busca mostrou delas. O que ficou sem
confirmar está no fim. Terceiro ler a mensagem não é problema pra ele, porque nada privado passa por lá.

**A escolha dele (31/12/2026):** grátis de verdade pra começar, e não um teste com prazo, com o pago já montado pra trocar. Custo pequeno pode, se for
melhor. Por enquanto é só pra ele; no futuro, até umas cinco pessoas da equipe recebem mensagem e ligação.

| | Grátis, pra começar | Pago, já montado |
|---|---|---|
| **Mensagem** | O número de teste da Meta. [Vence em uns 90 dias](https://www.initmax.com/wiki/zabbix-and-whatsapp-notification-integration/) e se renova à mão | Um número só do Solis: [R$ 0,035 por aviso](https://www.pinkapp.com/estudos/custo-whatsapp-api-por-pais). Dez por dia dão uns R$ 10 por mês |
| **Ligação** | O Telegram, pelo CallMeBot: sem prazo, sem garantia | A Twilio: uns US$ 5 por mês, com dez ligações de um minuto |

O número próprio não pode estar em uso no aplicativo do WhatsApp, e [sem verificar a empresa manda até 250 conversas por dia](https://blueticks.co/blog/whatsapp-api-without-meta-verification).
Tudo isso está construído (`backend/README.md`, "No WhatsApp dele", "O resumo do dia" e "A ligação").

## Mensagem

- **Receber** pede um endereço público, mas não um servidor: um túnel no PC resolve enquanto ele está ligado. O
  [Tailscale Funnel](https://sumguy.com/tailscale-funnel-vs-cloudflare-tunnel/) não pede domínio; o
  [Cloudflare Tunnel](https://recca0120.github.io/en/2026/04/14/cloudflare-tunnel-2026/) é grátis e pede. Chatbot que atende outras pessoas não pode depender do PC ligado.

## Ligação

| Caminho | Custo | Precisa de endereço público? | O que pesa |
|---|---|---|---|
| **Telefone comum, pela Twilio** | [US$ 0,0663 por minuto pra celular; número do Brasil US$ 4,25 por mês](https://www.twilio.com/en-us/voice/pricing/br) | Não, pra só falar: [o texto vai no pedido](https://www.twilio.com/docs/voice/api/call-resource) | Toca sem internet e sem app. O número do Brasil pede [documento com endereço](https://www.twilio.com/en-us/guidelines/br/regulatory) |
| **WhatsApp oficial** | [perto de US$ 0,011 por minuto](https://www.twilio.com/en-us/whatsapp/pricing) | Sim, ou [SIP](https://developers.facebook.com/documentation/business-messaging/whatsapp/calling/sip) | [Limite de 2.000 contatos por dia na conta](https://developers.facebook.com/documentation/business-messaging/whatsapp/calling). [Quatro chamadas seguidas sem atender tiram a permissão](https://developers.facebook.com/documentation/business-messaging/whatsapp/calling/user-call-permissions/): ruim pra urgência |
| **WhatsApp por fora (Wavoip)** | [R$ 169,90 por mês](https://wavoip.zdg.com.br/) | Não achei | Pelo QR do número: quebra os termos |
| **Telegram, pelo CallMeBot** | [grátis](https://www.callmebot.com/?p=5310) | Não | Até 256 letras, só fala, com falha conhecida de áudio no iPhone |

**Pra ficar: a Twilio.** É o que o OpenClaw usa no modo ["notify"](https://docs.openclaw.ai/plugins/voice-call): liga, fala e desliga, com o texto dentro do pedido. Pra
testar, a [conta grátis](https://www.twilio.com/docs/usage/tutorials/how-to-use-your-free-trial-account) vale 30 dias, liga só pra números confirmados e toca um aviso dela antes; por isso
o grátis ficou com o CallMeBot. Outro caminho grátis e sem prazo, com a voz do próprio Solis e conversa dos dois lados, é o [Linphone](https://www.linphone.org/en/faq/): pede mais construção.
Um número estrangeiro tem mais chance de cair no [anti-spam da operadora](https://www.ddi-ddd.com.br/noticias/anatel-bloqueio-spam-operadoras-ia-2026).

### Ligação em que os dois conversam

| Ferramenta | Custo por minuto, sem a telefonia | Onde o cérebro fica |
|---|---|---|
| **[LiveKit](https://livekit.com/blog/introducing-livekit-connectors) ou [Pipecat](https://docs.pipecat.ai/pipecat/features/whatsapp)** (abertos) | [LiveKit: 1.000 minutos grátis por mês](https://micdrop.dev/blog/livekit-pricing); mais o modelo de voz | **No Solis.** O agente roda no PC e é ele que se conecta |
| [ElevenLabs Agents](https://elevenlabs.io/docs/eleven-agents/whatsapp/outbound) | [US$ 0,08 mais o modelo; 15 minutos grátis](https://vyzr.ai/compare/elevenlabs-agents-pricing) | Neles. O mais rápido de montar: telefone e WhatsApp prontos |
| [GPT-Live, da OpenAI](https://developers.openai.com/api/docs/guides/voice-sip) | US$ 0,05 | Neles, e só com o modelo deles |
| [Vapi e Retell](https://devtoollab.com/blog/best-ai-voice-agent-platforms) | US$ 0,07 a 0,31 no total | Neles |

A regra "o corpo é do Solis, o cérebro se troca" aponta pro LiveKit ou o Pipecat, com o Gemini ao vivo que a voz do Solis já usa
([US$ 0,005 de entrada e US$ 0,018 de saída por minuto](https://foundrysoft.co/blog/gemini-3-8-live-voice-agent-latency-pricing)).

## O chatbot que conversa com outras pessoas

Pro futuro, dito por ele em 31/12/2026: um chatbot só pra todas as redes sociais, e não só o WhatsApp, que também ajude a prospectar.

**O que se usa no Brasil:** [n8n, Evolution API ou a API oficial, Redis e Supabase com RAG](https://github.com/Dimitrearaujo/n8n-agente-whatsapp-enterprise).
Três ideias pra trazer, sem o n8n no meio:
- [juntar as mensagens picadas](https://github.com/dudabarbozat/agente-sdr-whatsapp) por uns 10 segundos antes de responder;
- [pausar a IA](https://github.com/JoaoAnisio/n8n-whatsapp-ai-agent) quando uma pessoa assume a conversa;
- estados por contato (conversando, esperando aprovação, com a pessoa) e o aviso na hora em que passa pra ela.

**O que o Solis já tem:** o RAG (Conhecimento), os agentes e os avisos. **O que falta:** receber mensagem, os estados por contato e a base separada.

**A base tem que ser separada.** O chatbot nunca enxerga a memória, a agenda nem os documentos do Matheus: só uma base escolhida por ele pra isso. Quem conversa pode
tentar arrancar o resto, e instrução no texto não segura; o que segura é o chatbot não ter acesso. É o mesmo "cada agente com a própria base" que ele já decidiu.

**Primeiro contato frio não vai pelo WhatsApp.** A [política da Meta](https://aspa.chat/blog/outbound-whatsapp-politica-meta-alternativas) pede que a pessoa tenha aceitado receber, e a
[LGPD](https://guardachuva.digital/blog/lgpd-marketing-whatsapp-2026-checklist) se soma a isso. Pelas bibliotecas não oficiais, [spam é a causa mais citada de banimento](https://zenvia.com/blog/numero-banido-do-whatsapp/).
O caminho: e-mail, LinkedIn ou anúncio que abre o WhatsApp; quando a pessoa escreve, o chatbot assume.

**IA no WhatsApp do Brasil:** a restrição da Meta mira os assistentes de uso geral, e o [Cade abriu processo contra ela em 11/12/2026](https://painelpolitico.com/whatsapp-fecha-para-ias-rivais-menos-no-brasil), sem decisão final. IA de atendimento
aparece como um caso à parte. Conferir de novo antes de construir.

## Não confirmado

- Se o número de teste da Meta, que é dos EUA, pode **iniciar** ligação: ele está livre do limite de 2.000, mas o país está na lista dos bloqueados.
- Se a conta grátis da Twilio liga do Brasil pro Brasil, e com que número a ligação aparece na tela.
- O preço da Telnyx pro celular do Brasil, e a voz em português do CallMeBot.
- Se o plano grátis do LiveKit inclui ligar pra fora por um tronco de telefone de terceiro: as fontes discordam.
