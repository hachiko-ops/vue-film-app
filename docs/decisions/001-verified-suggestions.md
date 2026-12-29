# 1. Verify every suggested film on OMDb

**Status:** accepted

## Context

A language model can suggest a film that does not exist, or write its title in a form the film database does not recognise. In one early search, 2 of the 7 suggested titles were not found on OMDb.

The app shows a poster, year, and plot for each film, so a title without a match in the database is useless to the user, even when the film is real.

## Options

1. **Trust the model.** Simple and fast, but wrong titles reach the user.
2. **Check the titles after the answer.** The backend looks up each title and drops the ones it cannot find. This is reliable, but the user may be left with very few films, and the model never learns that a title was wrong.
3. **Let the model check while it answers.** Gemini receives a `verify_film` tool, and replaces the films that are not found before answering.

## Decision

Option 3, with option 2 as a safety net.

The prompt asks Gemini to verify every candidate, but a prompt is not a guarantee. For this reason the backend records which films the tool has really found, and looks up any other title itself. Only films with OMDb details are returned.

The tool answers with three values, not two:

- `true`: the film exists, keep it.
- `false`: the film is not in the database, replace it (at most three attempts).
- `null`: the check failed, for example because of a timeout. Keep the film, and the backend will check it again.

With only true and false, a network problem would look like a missing film, and Gemini would discard good suggestions.

## Consequences

- Every film shown to the user has a matching OMDb record.
- The films found by the tool are reused, so they are not requested from OMDb twice.
- Answers are slower, because each search needs several calls to Gemini and OMDb. If one Gemini call fails, the whole search fails.
- The lookup is by title only. For films that share a title, OMDb may return a different one from the film Gemini had in mind. Searching by title and year would reduce this risk.
- The number of titles not found is saved with each chat search, to measure the quality of the suggestions over time. It currently includes failed lookups too, so the two cases should be counted separately before relying on it.
