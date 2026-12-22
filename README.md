# Wiretap

<p>
  <img src="assets/wiretap.svg" alt="Wiretap logo" width="400">
</p>

Record phone calls on demand, using the normal phone app on your iPhone.

iOS does not let apps record calls, and Apple's own call recording is not
available in every country. Wiretap works around this with a conference call: you
merge your own [Telnyx](https://telnyx.com) number into a call, and it records
the conversation and saves it on your computer.

## How it works

1. During a call, add your Telnyx number as a second call.
2. Wiretap answers and starts recording. It only accepts calls from your number.
3. Tap **Merge Calls**.
4. When the call ends, the recording is saved as a WAV file in `recordings/`.

> [!IMPORTANT]
> **Get everyone's consent before you record.** Wiretap does not announce itself,
> so other people on the call will not know unless you tell them. Recording
> someone without their knowledge is illegal in many places. You are responsible
> for following the laws that apply to you and to the people you call.

## Requirements

- A mobile plan that supports conference calls
- A Telnyx account with a phone number that can receive voice calls
- [uv](https://docs.astral.sh/uv/)
- [ngrok](https://ngrok.com), or another way to give the server a public HTTPS address

Telnyx charges for calls and recordings, and your carrier may charge for the call
to your Telnyx number.

## Setup

1. Create your settings file, then fill in the values it describes:

   ```sh
   cp .env.example .env
   ```

2. Start the server:

   ```sh
   uv run python -m wiretap
   ```

3. In a second terminal, give it a public address:

   ```sh
   ngrok http 8010
   ```

4. In the Telnyx portal, open **Voice > Programmable Voice** and create a Voice API
   application:
   - **Webhook URL:** `https://<your-ngrok-address>/webhooks/telnyx`
   - **Webhook API version:** v2
   - **Numbers:** assign your Telnyx number

To check the setup, call your Telnyx number directly, say something and hang up.
A recording should appear in `recordings/` shortly afterwards.

## Good to know

- Only the part of the call after the merge is recorded.
- End the whole call when you are done. If only the other person hangs up, the
  recording line can stay connected.
- The computer running Wiretap must be awake and online during the call.
- Telnyx keeps its own copy of each recording until you delete it in the portal.

## Project structure

| File | Purpose |
| --- | --- |
| `wiretap/app.py` | Web server that receives Telnyx webhooks |
| `wiretap/recorder.py` | Decides what to do at each stage of a call |
| `wiretap/telnyx.py` | Telnyx API client |
| `wiretap/signature.py` | Checks that webhooks really come from Telnyx |
| `wiretap/models.py` | Telnyx data models |
| `wiretap/config.py` | Settings |

## License

[MIT](LICENSE)
