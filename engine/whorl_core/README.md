# whorl_core

| Path | What it does |
| --- | --- |
| `__main__.py` | Reads the command line and runs the command it names |
| [`commands/`](commands/) | One module for each command |
| `packages.py` | Installs what [`requirements.txt`](../requirements.txt) lists, once, and lets Python import it. What draws a PNG is a [list of its own](../requirements-draw.txt) |
| [`source/`](source/) | Lists the repo's code files and reads each one once |
| [`facts/`](facts/) | Says what one file holds: its functions, calls, loops, imports and exports |
| [`join/`](join/) | Connects the files: where each call leads, and what each loop is for |
| [`store/`](store/) | Keeps the result in `.whorl/graph.db` and brings it up to date |
| [`entries/`](entries/) | Finds where work enters the app, such as its web routes and queue workers |
| [`flows/`](flows/) | Draws what happens from each of those places to the reply, and the lists that lead there |
| [`system/`](system/) | Finds the apps in the repo and what they use, and draws them as the first picture |
| [`platform/`](platform/) | Finds what the app is deployed on, from its Terraform, Kubernetes, Cloud Run and Docker Compose files: services, databases, queues and who uses which |
| [`history/`](history/) | Maps past commits, and keeps what each of them changed |
| [`draw/`](draw/) | Draws what a change does to a function, a loop, a path, the whole system or its platform, as a PNG for a pull request |
| [`runtime/`](runtime/) | Adds up what traces say of the app while it ran: how often, how fast and how badly |
| [`postgres/`](postgres/) | Asks a PostgreSQL server about the tables and queries on the map |
| [`imports/`](imports/) | Finds the files that import each other in a circle, and draws them |
| [`data/`](data/) | Finds the tables and the code that uses each, for the page's Data view |
| [`machines/`](machines/) | Finds the statuses and flags that act as a state, for the page's States view |
| [`layout/`](layout/) | Draws folders, files, functions and loops as boxes and wires, each box with its column and row |
| [`rules/`](rules/) | Looks for problems on the map, and says where and why |
| [`names/`](names/) | Lists what can have a friendly name from Claude, and tells when the code behind one changed |
| [`serve/`](serve/) | Answers Claude's questions about the map, as an MCP server |
| [`session/`](session/) | What changed on the map since a Claude Code session started, for the hooks |
| [`export/`](export/) | Writes the whole map to `graph.json` and `findings.json` |
| `own_folder.py` | Makes the `.whorl` folder in a person's repo |
| [`mapfile/`](mapfile/) | Reads a map, checks it, and finds things in it |
| [`page/`](page/) | Writes the page a person looks at, and opens it |

A command only reads its options, calls the other folders and prints. Those never print and never exit, so anything can use
them. They raise an error, and the command says it in words.
