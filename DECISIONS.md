**Design Decisions for Aria Voice Support Agent**

**How the Pipeline Works**
A customer speaks in Chrome on our Next.js website. Audio goes through LiveKit Cloud to our Python worker. Inside Python, Silero VAD detects speech locally, Deepgram Nova 3 converts voice to text in English, Hindi, or Hinglish, Gemini 3.5 Flash Lite decides the reply or calls Python tools, and Sarvam Bulbul turns the reply back into speech. Orders, voice settings, call transcripts, and Policy Gap Radar items are stored in Neon PostgreSQL.

**Tools and Applications Used**
1. get_order_details - verifies order ID and last 4 phone digits and locks after 5 wrong tries
2. cancel_order - cancels verified Processing orders after a clear yes on the next turn
3. transfer_to_human - shows handoff card and logs uncovered questions to Policy Gap Radar
4. Next.js and React - runs call UI, Voice Control Panel, Call History, Radar, and API routes
5. LiveKit Cloud - streams WebRTC audio, live events, and hosts the Python worker
6. Silero VAD - detects speech start and stop locally in Python for free
7. Deepgram Nova 3 - transcribes English, Hindi, and Hinglish speech to text
8. Google Gemini 3.5 Flash Lite - decides replies, runs Python tools, and summarizes calls
9. Sarvam Bulbul v3 - generates Indian voices with 0.7x to 1.3x speed control
10. Neon PostgreSQL - stores orders, voice settings, call records, transcripts, and policy gaps
11. GitHub and Vercel - hosts code and auto deploys the web app

**Who Uses This**
Customers use the browser call button with no login to check orders, cancel orders, or ask Aura Skincare policies. Support managers use the Voice Control Panel to adjust speed, tone, voice, language, reply length, and offers, and use Call History and Policy Gap Radar to inspect calls and unanswered questions.

Three Choices Made and Rejected Options
1. Separate STT, LLM, and TTS pipeline over LiveKit instead of a single realtime voice model. Sarvam handles Indian accents, Hinglish, and speed control from 0.7x to 1.3x well on free credits, and separate pieces let us measure delay at each step.
2. Next.js in JavaScript on Vercel plus LiveKit Cloud instead of plain Vite React plus a separate FastAPI server. Next.js gives both React UI and server API routes in one place, keeping secret keys off the browser and avoiding a third deployment with CORS and sleep delays.
3. Python enforced tool checks and Neon PostgreSQL instead of prompt only rules and local files. AI prompts can be tricked or ignored, so Python code enforces order verification, Processing status checks, two turn confirmation, and a 5 attempt lockout while Neon saves data across refreshes.

Problems Caught While Testing
1. Slow replies and retired model: Google gave a 404 for gemini 2.5 flash lite, so we moved to gemini 3.5 flash lite. It took over 3 seconds to start replying until we set minimal thinking, and turning off remote turn detection in favor of local Silero VAD with a 0.85 second wait dropped reply delay from 3.44 seconds to around 1.5 seconds.
2. False red error banner: During live browser testing, Aria kept answering normally while a red Provider Unavailable alert appeared. LiveKit fires error events even on brief auto retried hiccups, so we filtered recoverable errors in Python and cleared stale alerts on the next reply.
3. Unverified expired product handoff: When testing with only a name and an expired cream, Aria handed off right away without asking for the order ID and last 4 phone digits first. Python kept Customer and Order marked Unverified, and we updated the prompt so Aria asks for verification first on damaged or expired items.

What Breaks First With 50 Calls at Once
LiveKit Cloud free plan allows only 5 concurrent calls, so 45 callers fail immediately. Next, Gemini free tier hits 429 per minute rate limits, and Neon free database connections plus Vercel in memory rate limits break under 50 parallel requests because in memory counts do not share across serverless instances.

Future Security and Production Fixes
Right now verification relies on order ID and last 4 phone digits, which means anyone who knows both values for another person could cancel their Processing order. In production, I would add an SMS or WhatsApp OTP before cancellation. Also, human handoff is simulated on screen today and should route to a live agent queue or support ticket system in production.
