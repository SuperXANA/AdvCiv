# LLM diplomacy test setup

AdvCiv can use an OpenAI-compatible server to generate short AI diplomacy
lines. This changes dialogue text only. The game still chooses diplomacy
actions and player-response buttons as before, and the original XML text remains
available when generation is unavailable or still in progress. The test
producer covers unparameterized AI greetings and a small set of generic
follow-up lines in single-player only.

The request includes the selected authored line and, when available, up to six
localized voice examples from the mod's `CIV4DiplomacyInfos.xml` responses.
Examples must match the AI speaker's civilization and leader, its attitude
toward the recipient, and its relative power. A dimension with no enabled
entries is unrestricted. Speaker-specific responses take priority over
civilization-specific ones. Generic follow-ups can borrow a matching named
greeting for style, but the model is asked to paraphrase only the current line.
Empty or untranslated samples are skipped. Leaders without authored voice
examples still use the existing paraphrase and XML fallback paths.

## Local or LAN server

1. Start an OpenAI-compatible server that serves
   `POST /v1/chat/completions`. By default the game connects directly to
   `http://127.0.0.1:8080`.
2. Set `LLM_DIPLOMACY_MODEL` in `Assets/XML/GlobalDefines_advc.xml` to the
   server's exact model identifier. The shipped value `local-model` is an
   example. If needed, change the host and port in the same file. Restart
   the game after editing it.
3. In single-player, open a conversation with an AI leader you have already met.
   The first greeting uses the original XML while the request runs. Wait for
   the server to finish, then reopen the conversation with the same leader on
   the same turn to see the generated text. The generic "Something else"
   exchange can also trigger a request. If no suitable response is ready, XML
   stays in use.

Use a bare hostname or address for the host, with no scheme, port, path or
credentials. The default policy accepts IPv4 loopback (`127.0.0.0/8`) and
private IPv4 ranges (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`).
You can use a LAN DNS name or a Windows hosts-file name that resolves to an
allowed address. In local-only mode the connection is pinned to that IPv4
address. A private HTTPS server in this mode needs a trusted certificate
valid for the pinned address. Requests do not follow redirects or use a
system proxy.

| Define | Default | What it sets |
| --- | --- | --- |
| `LLM_DIPLOMACY_ENABLED` | `1` | Set to `0` to turn off generation and keep all text authored in XML. |
| `LLM_DIPLOMACY_HOST` | `127.0.0.1` | Server hostname or address. |
| `LLM_DIPLOMACY_PORT` | `8080` | TCP port, from 1 through 65535. |
| `LLM_DIPLOMACY_MODEL` | `local-model` | Model identifier sent to the server. |
| `LLM_DIPLOMACY_ALLOW_PAID` | `0` | Set to `1` to explicitly allow a public endpoint over HTTPS. |
| `LLM_DIPLOMACY_HTTPS` | `0` | Set to `1` for HTTPS. Required for public endpoints. |

## Opt in to a public server

If you want to use a public model service, set both
`LLM_DIPLOMACY_ALLOW_PAID` and `LLM_DIPLOMACY_HTTPS` to `1` and set the
service's hostname, port (usually `443`) and model. The server must provide
the same OpenAI-compatible route and a valid TLS certificate. If the service
requires bearer authentication, set `ADVC_LLM_DIPLOMACY_API_KEY` in the
environment inherited by the game process. Do not put the key in XML. The
client sends this header only when both paid access and HTTPS are enabled.

The opt-in governs where the game sends prompts. The game cannot tell whether
a LAN server forwards its requests or charges for them. Check that server's
configuration before using it.

## Test without a model service

See the [LLM diplomacy test instructions](../Tests/LLMDiplomacy/README.md) for
the C++03 and Windows WinINet tests. The Windows transport test uses a
loopback mock and does not need a model, API key or paid endpoint.

For an in-game check without a model or compiler, run this on the same machine
as the game with Python 3.8 or later:

```text
python Tests/LLMDiplomacy/run_wininet_test.py --serve-only
```

With the default XML, watch for a `POST /v1/chat/completions` in the console.
The next eligible conversation can display "Welcome to our court, traveler."
Use `--port` if 8080 is in use and set the same port in XML. Stop the server
or set `LLM_DIPLOMACY_ENABLED` to `0` and check that diplomacy still shows the
original XML.
