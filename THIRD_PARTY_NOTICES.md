# Third-party notices

Wikivoyage text and adaptations are attributed to Wikivoyage contributors under
[CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/); see
[the data notice](data/LICENSE.md), per-document provenance and source histories.
The [Wikimedia reuse terms](https://foundation.wikimedia.org/wiki/Policy:Terms_of_Use/en#7._Licensing_of_Content)
permit article links as attribution. Retain those links, licensing and modification
notices, and the applicable ShareAlike terms when redistributing adapted text.
No images or Wikimedia trademarks are bundled as branding.

The pinned [MiniLM model](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2)
and [Qwen3-8B](https://huggingface.co/Qwen/Qwen3-8B) model cards identify Apache 2.0.
Weights download separately into local volumes; they are not part of this Git
delivery or the application image. Preserve upstream license/notices if separately
redistributing weights. The Ollama image is upstream software with its own
[MIT license](https://github.com/ollama/ollama/blob/main/LICENSE) and bundled third-party
components; using its image does not relicense those components.

Python dependencies retain their upstream licenses. Exact versions and source
distributions are recorded in [uv.lock](uv.lock); installed distributions include
their respective license metadata. This notice is not a claim that all dependencies
share a single license. TripPilot application code is provided for this assessment
submission without a separate permissive open-source license; this does not change
any third-party license or notice above.
