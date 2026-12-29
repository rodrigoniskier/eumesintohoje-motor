# Motor do @eumesintohoje

Parte do **Painel de produção dos canais**, ferramenta de uso pessoal do Prof. Rodrigo Niskier. [Política de privacidade](PRIVACIDADE.md) · [Termos de uso](TERMOS.md)

Programa que monta e programa os vídeos diários do canal [@eumesintohoje](https://www.youtube.com/@eumesintohoje). Aqui fica **só o programa**: nenhum vídeo, gravação, texto do livro, senha ou acesso.

## O caminho de um dia

1. O painel do canal (Apps Script, na conta do autor) vê que a gravação, as cenas e o roteiro do dia estão no Drive e manda um pedido lacrado para cá.
2. **Montar** (`montar.yml`): transcreve a voz na própria máquina, acha o tempo de cada fala, faz a câmera lenta das cenas novas, monta o vídeo completo (16:9) e o Short (9:16), confere e devolve tudo ao Drive. Não publica.
3. O autor vê no painel e aprova.
4. **Publicar** (`publicar.yml`): confere que o vídeo é o mesmo que ele aprovou e programa no YouTube e no Blogger. No Instagram, publica na hora, porque a interface oficial não programa. O TikTok fica fora: ele não aceita aplicativo feito para a própria conta.

## Regras que o programa cumpre

- Sem aprovação registrada para aquele arquivo exato, nada sai. Se o vídeo ou o texto mudar depois do sim, ele para.
- Antes de enviar, grava que vai enviar; depois, grava o código que a rede devolveu. Resposta perdida vira aviso, não segunda publicação.
- Confere canal, blog e perfil antes de cada envio.
- Gravação diferente do roteiro (fala pulada, repetida ou trocada) não é montada; o painel mostra qual fala.
- Todo vídeo leva o selo de conteúdo sintético, porque as cenas são geradas por IA.

## Segurança

- O único segredo deste repositório é `MOTOR_CHAVE`. Ela abre os pedidos do painel, que são cifrados e autenticados e valem 45 minutos. Os acessos das contas ficam no painel; aqui chegam só acessos temporários.
- O registro das execuções é público e não mostra texto de roteiro nem endereço de arquivo.
- As tarefas só começam por pedido de quem tem permissão de escrita aqui. Contribuições de fora rodam apenas `testes.yml`, que não usa segredo.

## Testes

```
python testes/testar_publicar.py     # publicação contra contas simuladas, com quedas de propósito
python testes/testar_plano.py        # sincronia, cenas e nomes de arquivo
```

O teste completo (`Testes`, com a opção "Também montar um dia inventado") cria voz e imagens artificiais e roda a montagem inteira.

## Pacotes

`ferramentas/empacotar.py` junta os roteiros, cenas e textos de cada dia num zip, no formato que o motor lê. O zip fica no Drive do autor.
