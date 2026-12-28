# Model packages

`packages/<id>.json` says everything a program needs to know to run one model on
somebody's GPU: which files, under which licences, on which cards, with which
engine, and how to tell that it works. An installer reads this file and has no
code of its own for a model or for a kind of model. A new model is a new file
here and an engine package.

    python3 packages/check.py                              # every package
    python3 packages/check.py packages/<id>.json           # one
    python3 -m unittest discover -s packages/tests

Standard library only, no network. The exit code is 1 if there is a problem.

This is a draft of format 1. No program reads it yet.

## Who decides what

| Decides | About |
|---|---|
| the chain, through the manifest and registry under `models/` | file hashes, environment class, thresholds, price, accepted sizes. Those files cannot change once registered. A package names them by address and SHA-256 and does not copy them |
| the package file | everything the chain does not know: licences, needs, measurements, how to reach the engine, state. Changed by a reviewed pull request in this repository |
| governance on the chain | which environment classes and checking seats are accepted. A package only reports the result |
| `check.py` | whether a package may have the state it claims |
| people who can merge into `main` here | everything above except the chain. An installer trusts an engine package because its SHA-256 is in this branch, so merge rights are the root of that trust |
| the operator | whether to run the model, after reading the licence terms |

The few values that a program needs before it has read the manifest are repeated,
and the checker compares each of them: `chain_model_id`, `profile_version`,
`min_price_bid`, `env_class_id`, `registry_entry`, `cpu_model`, the card's name
and memory, repository and revision, `task_type`, `max_opening_bytes`, `limits`,
`input_encrypted`, and the `license_ref` quoted as a licence source. The file
lists of registry and manifest are compared with each other.

## Unknown values

Nothing is guessed. A value that is missing is `null`, with the reason next to it:

    "disk_gb": null, "disk_gb_unknown": "Not measured."          somebody has to find it out
    "cpu_model": null, "cpu_model_none": "Not bound to a CPU."   there is no such thing

Exactly one of the two must be there. `_none` is accepted only for fields marked
"none" below. The checker lists every unknown. Each field has a first state in
which it must be known; the column "Known from" gives it.

## States

| State | Meaning |
|---|---|
| `draft` | being written; may be unregistered. Nothing may be installed from it |
| `testnet` | every row is registered. Only by arrangement: an installer must not offer it by itself |
| `open` | anybody may install it. Needs all of: a published engine package, not withdrawn, for every row; every licence verified and commercial use allowed; redistribution allowed for everything in the engine package; every row calibrated on a named card; one row with `onboarding` `open`; evidence for each of these claims; a safety component if it makes images or video; no content in logs and telemetry off; a self-test; everything known except `share_card` |
| `retired` | not to be installed; `retire_on` is the date |

## Fields

A `note` may be added to any object. Any other extra field is an error. Dates
other than `retire_on` cannot be in the future.

Evidence is either `path` and `sha256` of a file in this repository, or `url`, an
https address that contains a full 40-digit commit.

### Top level and `lifecycle`

| Field | Known from | Meaning |
|---|---|---|
| `format` | draft | `1`. A program refuses a format it does not know |
| `id`, `label` | draft | file name without `.json`; name to show |
| `state`, `state_date` | draft | see above; the day this file took that state |
| `retire_on` | open, none | last day; later than `state_date` unless the state is `retired` |
| `successor` | open, none | package id that replaces this one |
| `on_replacement` | open | what a node on a replaced `profile_version` does: `old_nodes` is `keep_serving`, `finish_then_stop` or `must_upgrade`, within `notice_days` |

Several rows of `support` may differ only in `profile_version`; the highest is the
current one, the others fall under `on_replacement`.

### `components`: the files, each with its licence

One entry per file or group of files that share a source and a licence. Text
encoder, VAE, LoRA and safety models are entries of their own.

| Field | Known from | Meaning |
|---|---|---|
| `id`, `role` | draft | `role`: `model`, `text_encoder`, `vae`, `lora`, `config`, `safety`, `other` |
| `repo`, `revision`, `path_prefix` | draft | Hugging Face repository, full commit, folder before the registered path (may be empty) |
| `registered_files` | draft | names or patterns (`vae/*`) of registered files. Every registered file must belong to exactly one component. Hashes are read from the registry, or from the manifest if there is no registry |
| `extra_files` | draft | files that are not registered, with `path` and `sha256`. A component has either these or registered files |
| `licence` | draft | see below |

`licence`:

| Field | Known from | Meaning |
|---|---|---|
| `name`, `text_url` | open | as one of the sources writes it; null while they disagree |
| `status` | draft | `unverified` or `verified` |
| `sources` | draft; `says` open | `url`, what it `says` (empty if it is silent, unknown if it could not be read), `read_on`. A component always has two: the page of its own repository at the pinned revision (`https://huggingface.co/<repo>/blob/<revision>/README.md`), and the manifest's `license_ref` if the registration names that repository. Sources that disagree are listed on every run |
| `terms` | open | `commercial_use`, `revenue_limit_usd` (none), `forbidden_regions`, `redistribution`, `attribution`, `use_restrictions` (none), `pass_on_restrictions` (must they be passed on to users) |
| `check` | open | `by`, `on`, `conclusion`, `evidence`: who read the text, when, why this name is right if the sources disagree, and where that is written down |

A person verifies a licence. A tag on a model page is a source, not a check.

`redistribution` must be true for `engine.licences`, because the engine package is
handed out. For `components` it is recorded but does not decide: every node
downloads those files itself from the publisher's repository. If an engine package
contains weights, they are handed out too and need an entry in `engine.licences`.

### `engine`: belongs to the model, not to a medium

| Field | Known from | Meaning |
|---|---|---|
| `name` | draft | for people; programs must not decide anything by it |
| `publisher` | open | who publishes the packages |
| `packages` | open, none | list of `version`, `url`, `sha256`, `published_on`, `env_class_ids`, `chain_model_ids`, `withdrawn`. `version` and `sha256` are never used twice, withdrawn ones included. Null means none is published, and then the state cannot be `open` |
| `env_class_ids` | testnet, none | environment classes the package is built for. Changed engine code is another class and needs another registration, so a new package never silently serves an old row |
| `chain_model_ids` | testnet, none | for rows without an environment class (text): the chain models the package was made for. Such a row matches no package that does not name it |
| `withdrawn` | draft, none | `on` and `reason`. A bad version stays in the list with this set; installers refuse it |
| `on_withdrawal` | open | what a running node does then: `finish_then_stop` or `stop_now` |
| `connection` | draft | how the node reaches the engine, below |
| `licences` | draft | `covers` and `licence`, one entry for the engine's own code and one for each thing shipped in the package |

`connection`:

| Field | Known from | Meaning |
|---|---|---|
| `protocol` | draft | the requests the node sends. Any name; the node program must know it |
| `link` | open | `plain_loopback`, or `mutual_tls_tunnel`: a TLS 1.3 tunnel with client certificate in front of the engine |
| `credentials` | open | secrets the node presents, by file name; may be empty |
| `node_data_listener` | open | whether the engine fetches files from a listener of the node |
| `health` | open | `path`, and what `passes` |

### `needs`

`os`, `arch` (draft); `driver_min`, `ram_gb`, `disk_gb` and `ram_disk_basis`
(`planned` or `measured`) (open). What depends on the card is in `support`.

### `variants`: what can be ordered

Sizes of one model that share files, engine and licences are variants of one
package. A variant has its own chain model.

| Field | Known from | Meaning |
|---|---|---|
| `id`, `label` | draft | unique over all packages; the name an operator chooses |
| `profile_kind` | testnet | the kind the node program is configured with |
| `task_type`, `input_media_types`, `output_media_type` | draft | the interface |
| `max_opening_bytes` | testnet | largest evidence file |
| `limits` | open | the largest value of every whole-number quantity in the registry's `specs`, all of them, under the same names. So `loras` 0 says that no LoRA is accepted. Without a registry: `context_length` as in the manifest. The exact combinations are in the registry |

### `cards` and `support`

`cards` has `id`, `gpu_name` (exact) and `vram_mib` (lowest, highest, within 10 percent). `support`
has one row per card x network x profile version (x variant x CPU, where that
matters). What is not listed is not supported.

| Field | Known from | Meaning |
|---|---|---|
| `card` | draft, none | none: the registration names no card |
| `variant`, `network` | draft | the registration files must lie in the folder of that network |
| `profile_version`, `chain_model_id`, `manifest_url`, `manifest_sha256`, `min_price_bid` | testnet | |
| `registry_url`, `registry_sha256`, `registry_entry`, `env_class_id` | testnet, none | none together: the manifest names no registry |
| `cpu_model` | open, none | the CPU the registration is bound to |
| `registered` | draft | the chain has it |
| `calibrated` | draft | honest and altered outputs were measured on this card and the thresholds set from them |
| `calibrated_evidence` | open, none | the report. None exactly if `calibrated` is false |
| `cross_host_checked` | draft | results were compared between hosts with this card |
| `cross_host_evidence` | open, none | the report. None exactly if `cross_host_checked` is false |
| `onboarding`, `ask_first_reason` | draft; reason none | `open` needs both of the above. `ask_first` needs a reason. `open` has an effect only if the package is `open` too |
| `free_vram_mib` | open | free memory needed before the start |
| `share_card` | never | may another model use the card at the same time; unknown means no |
| `vram_peak_mib`, `vram_peak_method` | open | highest use, and how it was measured |
| `cold_start_s`, `longest_order_s` | open | start to first order; longest single order |

### `safety`, `privacy`, `self_test`

| Field | Known from | Meaning |
|---|---|---|
| `required_components` | open, none | components with the role `safety` that must run. Never none for a package that makes images or video. For speech and text, none needs its reason |
| `removal_is_detected` | open, none | true or false: a node without them is detected. Must be true if any are required; how is not published here |
| `input_encrypted` | testnet | as registered. Even if true, treat the operator of the machine as able to read prompts and results |
| `logs_without_content` | open | no prompt, file or result in any log |
| `telemetry_off`, `telemetry_env` | open; draft | no program reports to its maker; variables set for that |
| `evidence` | open | where the two claims above were tested |
| `self_test.cases` | open | `id`, `variant`, `request` and `inputs` (files of this repository: `path`, `sha256`), `pass_if`: list of `measure`, `op` (`eq`, `le`, `ge`), `value`. The engine package reports the measures; the installer only compares numbers. Every variant needs a case |

## Not for this repository

Prices and drafts of any hosted service, host names, addresses and folders of
machines. The checker looks for the obvious ones; the reviewer looks for the rest.

## What needs a change of `check.py`

A new model, engine package, protocol, health check, task type, media type or card
does not. These do:

- a component `role`, a `link` between node and engine, an `arch` or an `os` that is not in its list;
- a registry with another `format` or layout, or a manifest with another layout;
- a new `network`, with the folder of its files;
- weights that are not on Hugging Face.

An installer has to learn a new `link`, `arch` or `os` as well.

## What the checker cannot see

Whether the chain really has a registration, whether a licence was read well,
whether the list of things in an engine package is complete, whether an address
answers, whether evidence says what is claimed, whether a self-test means
something, whether a number was measured. That is what the review is for.
