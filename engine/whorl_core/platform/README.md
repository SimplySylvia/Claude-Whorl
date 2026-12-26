# platform: what the app is deployed on

| File | What it does |
| --- | --- |
| [`values.py`](values.py) | What a setting can be: known, a text with parts only the cloud knows, or not known, with what it comes from |
| [`hcl.py`](hcl.py) | Reads a Terraform or OpenTofu file into blocks and settings |
| [`evaluate.py`](evaluate.py) | Works out what a setting says |
| [`functions.py`](functions.py) | Terraform's own functions, such as `merge` and `format` |
| [`modules.py`](modules.py) | Follows modules, `count` and `for_each`, and gives each resource its settings |
| [`sorts.py`](sorts.py) | The sorts of parts there are, whichever cloud they are in |
| [`aws.py`](aws.py) | Which AWS resources have a box, and which only join others |
| [`google.py`](google.py) | The same for Google Cloud |
| [`registry.py`](registry.py) | What a module makes whose files aren't in the repo, by its address |
| [`containers.py`](containers.py) | What runs on a part: its image, ports and settings |
| [`objects.py`](objects.py) | Which Kubernetes objects have a box when Terraform makes them |
| [`facts.py`](facts.py) | What is told about a part, and how a value is found with its line |
| [`eviction.py`](eviction.py) | What a cache does when it is full |
| [`lost.py`](lost.py) | Finds the databases, buckets and queues that a change would delete or replace |
| [`idle.py`](idle.py) | Which parts have no CPU between requests |
| [`patience.py`](patience.py) | How long a part waits for an answer, also when no file says it |
| [`parts.py`](parts.py) | Turns resources into parts, and follows what leads where to join them |
| [`yaml_text.py`](yaml_text.py) | Reads YAML into settings that know their lines |
| [`images.py`](images.py) | What an image is that many apps use, such as `postgres` |
| [`hosts.py`](hosts.py) | Joins parts by the host names in their settings |
| [`compose.py`](compose.py) | Reads Docker Compose files, with those they include, extend or override |
| [`kubernetes.py`](kubernetes.py) | Reads Kubernetes objects from YAML, and Cloud Run's services and jobs |
| [`find.py`](find.py) | Finds each platform in a repo, one for all its environments |
| [`match.py`](match.py) | Finds which app of the repo each part runs, and why |
| [`draw.py`](draw.py) | Draws a picture of each platform, and one that leads to them when there are several |
| [`arrange.py`](arrange.py) | Gives its boxes their places, with a frame around each part of the network |
| [`said.py`](said.py) | Keeps what people say about that, in `.whorl/overrides.json` |

**It only reads files.** It never opens Terraform's state, `.tfvars` or `.env` files, never signs in to a cloud, and never runs Terraform. Of
a secret it knows the name.

**How a setting is worked out.** Variables take what their module is handed, or their default. What only the cloud knows, such as the address
of a database, stays open, and Whorl keeps which resource it comes from. That is how it knows that a service with
`redis://${aws_elasticache_cluster.jobs.…}` in its settings uses that cache.

**How parts are joined.** A wire goes from one part to another when the settings of the first lead there. It passes what has no box of its
own, such as a listener, a role or a target group. It never passes a network, a security group, a key or a log group, since nearly everything
is joined by those. There are three sorts: `sends` (the platform hands traffic or work on), `uses` (a part is told of another) and `may use`
(it only has the right to).

**In Docker Compose and Kubernetes** a part is asked by its name, so an address such as `redis://cache:6379` in the settings of one leads to
the other. In Kubernetes the name is that of a Service, which chooses its parts by their labels. A folder called `k8s`, `kubernetes`,
`manifests` or `deploy` is one platform, with all folders in it.

**Which counts.** Files for a cloud come before Docker Compose, which is often for work on one's own computer. A second Compose file that
only says how to build the same services is part of the first.

**Which app a part runs.** The first of these that says something counts, and the match keeps the reason: what a person said, the folder of
the Dockerfile it is built from, the name of its image or its own, the image of another part that is matched, and last a port that only the
two have. A name is compared by the words that tell it from its neighbours, so `shop-prod-api` is `apps/api`. When two reasons lead to
different apps, nothing is matched. A wrong match is worse than none.

**What isn't seen:** Helm's own templates, Kustomize's changes for one environment, values given only when Terraform is run, what a module kept elsewhere makes inside, and Terraform written as JSON.
