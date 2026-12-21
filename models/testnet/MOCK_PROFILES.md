# Testnet mock profiles (`mock-*`)

The directories `mock-image-illustrious-xl`, `mock-audio-qwen3tts` and `mock-video-wan22-i2v-a14b` hold
**mock profiles for the testnet latency baseline. They correspond to no real model.** Their Workers run a
GPU-free stand-in engine that returns synthetic, deterministic files (a PNG, a PCM16 WAV, an MP4-shaped
file) after a configured delay, so that the network's own overhead (Builder, chain, api, delivery) can be
measured without GPUs.

How they are derived from the real testnet registries, and why they cannot be mistaken for them:

- Each registry is a copy of the real one (`image-prodspec-pro6000s-amd`, `audio-qwen3tts-pro6000s`,
  `video-pro6000s/v2`) with one extra member in `env_class`: `latlab_mock`. This gives a new
  `env_class_id` and therefore new model ids (`registration_hash`) for every entry. The real registries and
  their ids are unchanged.
- Entry names carry the `mock-` prefix; the entry contents (specs, sizes, step counts, order input) are
  the real ones, byte for byte, so orders, prices, timeouts and verification sampling match the real models.
- The chain profiles are registered by separate proposer accounts, so their hub model ids are new as well,
  and their display names start with "Mock".

| Entry | registration_hash | Manifest |
|---|---|---|
| mock-illustrious-xl | 0xc74f05d4874a2532c8652c9d495b48826c96a26349f605f30d486967e67c9f0a | mock-image-illustrious-xl/image/ |
| mock-qwen3tts-1.7b-custom-pro6000s | 0xfb87f1825071cec07ce4227add83bf75829845759fd5ee31f5a89b79e1cb7267 | mock-audio-qwen3tts/speech/ |
| mock-wan22-i2v-a14b | 0x34902a935ac3bc9a27a5a8983a23adaaaa5cf7e063a5a1b68c53ce9823dd683d | mock-video-wan22-i2v-a14b/video480/ |
| mock-wan22-i2v-a14b-720p | 0x4424a012e52a6e1b58d438a3473b6e9a8c7e1e635a7b47a7597b86571ced61bd | mock-video-wan22-i2v-a14b/video720/ |
