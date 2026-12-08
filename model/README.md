# model/

Bake-off, fine-tuning and model cards for the sheet reader.

## What belongs here

The bake-off harness and its results, the fine-tuning configuration, conversion notes for CPU
runtimes (GGUF, ONNX, Paddle, llama.cpp), the model card, and the failure examples that go with
it. The CPU slate in plan section 13 is the working set: the PP-OCRv6 medium detector plus
recogniser is the serving path, and every VLM class model is an escalation path for rows the
pipeline flags.

## What is deliberately not here yet

Nothing. This directory is empty apart from this README. No weights, no configs, no conversion
scripts and no model call. Weights total roughly 95 GB for the full slate, there is no GPU on
our infrastructure, and free disk is 5.2 GB here and 17 GB on the VPS, so the bake-off needs a
rented GPU box or a reduced CPU bracket before it can run. That decision is not this ticket.

## Rules that apply when code lands here

Inference for the public service must run on CPU. Publish the model card, the training data
sheet, per-field accuracy, accuracy by image-quality band and failure examples. Report the
Qwen3-VL pair and olmOCR as one family because they correlate. No licence that excludes
territories or carries a non-compete, per the exclusions in plan section 12.

## Owner

Pierce.
