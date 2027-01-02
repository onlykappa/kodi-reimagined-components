# "Is this Windows?" on a TV

Our code asks `os.name == 'nt'` (or `p2p_switch.windows()`, `System.Platform.Windows`) for different reasons. `questions.json` gives the TV's answer for each one, in the order of the file.

## To add or change one
1. Ask what the line is for, and take the first that fits:
   - **N** it is about torrents or the P2P engine. A TV has none: no.
   - **S** it needs Windows itself: a Windows call, a program, a browser, a mouse or keyboard, the clipboard, a file lock, the taskbar, a folder of the PC. No.
   - **P** it is about the page or how our app behaves there: the wide page, its own window, its order, its timing. A TV has the PC's pages: yes.
2. Write the letter at its place in the file's row of `questions.json` (one letter for each question, top to bottom).
3. `python scripts/tv_questions.py --accept`, then `python scripts/test_tv.py Questions`.

When the same line asks for two reasons at once, split it in two. When nothing fits, ask the TV coder; never guess, the build stops by itself.

## Why, by folder
| Folder | Letter | Why |
|---|---|---|
| accounts | P | the setup pages are the wide ones |
| accounts | S | opens a browser (a TV shows a picture and a code), or saves a file the way Windows wants it |
| addons | N | keeps the engine and its helpers |
| addons | P | the add-on pages are the wide ones, with no Share sheet or Files app |
| addons | S | removes what an old Windows version left behind |
| base | N | starts, asks or reports the engine |
| base | P | one press opens one page; the wide pages have windows of their own |
| base | S | Windows' file lock, its notifications, a folder of the PC for the log |
| debrid | P | the words and the order of the wide page |
| debrid | S | opens the PC's browser, or words for the PC's own sign-in |
| downloads | N | looks for a torrent when nothing else is found |
| downloads | P | the download card and its waiting circle are the wide ones |
| downloads | S | the folder of the PC and its own notice |
| drive | P | the accounts page is the wide one |
| drive | S | bigger stores and longer trust, for a PC's memory and disk; a TV keeps the small ones |
| library | P | Back and the rows of the wide page |
| library | S | waits for a file that Windows still holds |
| links | N | offers a torrent beside the hosted files |
| links | P | the wide page does the search itself |
| links | S | the browser helper for Chrome |
| live | P | the wide page's own opening and timing |
| p2p | N | the engine; files here that are not in the table are N throughout |
| p2p | P | asks what is playing before a page is left, not the engine |
| pages | N | shows a torrent button |
| pages | P | the wide pages, and no finger to catch |
| pages | S | asks Windows how long a key is held |
| player | N | waits for the engine |
| player | P | the wide controls |
| player | S | Windows' own colours and picture helpers |
| providers | N | searches torrents or shows their sign |
| providers | P | the wide providers page |
| providers | S | the PC waits for every list; a TV stops when enough is found, like the phone |
| settings | N | messages about the engine |
| settings | P | the wide settings, and no finger to guide |
| sports | P | the wide sports pages |
| sports | S | a helper program of the PC |
| streaming | N | a torrent as the way to play |
| streaming | P | what the wide app tries, and in which order |
| streaming | S | measures or closes the PC's own player |
| tv | S | sending to another TV; a TV does not send |
| deck-picker | P | keys choose a card, no finger |
| watch | N | offers a torrent, or says why there is none |
| watch | P | the wide watch card and Continue |
| watch | S | dates and file ends as Windows keeps them |
| windows | P | the pages themselves |
| windows | S | programs, sending to a TV and calls of Windows |
