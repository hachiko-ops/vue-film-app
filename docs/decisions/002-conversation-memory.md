# 2. Give the assistant a memory of the conversation

**Status:** accepted

## Context

Each message was sent to Gemini on its own. The assistant could ask "a classic or something more recent?", but when the user replied "more recent", it no longer knew what the question was about.

The backend already saved each exchange in the database, but never read it back.

## Options

1. **A summary written by Gemini.** Each answer includes a short summary of the conversation, which is sent with the next message. Its size stays small, but details are lost at every rewrite, and a mistake in one summary is carried into the next ones.
2. **The latest exchanges from the database.** The last messages are sent again as they were. Nothing is rewritten, but older messages are forgotten.
3. **Both.** The latest exchanges, plus a summary of the older ones. It suits long conversations, but it is more complex.

## Decision

Option 2, with the last five exchanges.

Conversations about choosing a film are usually short, and a reply such as "more recent" only makes sense next to the exact question it answers. The data was already there, so no new table or field was needed.

- **Only what is needed is sent:** the user's message, the suggested titles, and the follow-up question. The full film details stay out, to keep the requests small.
- **The history does not depend on Gemini:** the search service builds a plain list, and the Gemini class converts it to its own format. Another AI provider would only need its own conversion.
- **The rules are separate from the messages:** they are sent as a system instruction, so they are not mixed with what the user writes.

The session ID, the messages, and the latest results are kept in the browser's `sessionStorage`. They survive a page refresh and end when the tab is closed, so the assistant does not bring up a conversation the user can no longer see. Before, the ID was in `localStorage` and never expired, so unrelated searches made weeks apart belonged to the same session.

## Consequences

- Short replies are understood, and films already suggested are not proposed again unless the user asks for them. Both depend on the model following the prompt, not on a check in the code.
- After five exchanges the oldest ones are forgotten, including any filter stated only there. If conversations become longer, option 3 is the next step.
- Closing the tab ends the conversation, and there is no way to reopen an old one. The exchanges are still in the database, so a history page could be added later.
