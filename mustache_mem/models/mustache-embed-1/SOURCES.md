# mustache-embed-1

The embedding model of mustache-mem. Copyright (c) 2026-2027 TheSanchezian, MustacheOS. The license is the license of mustache-mem (see `LICENSE` in the repository).

62,500 words, 256 numbers for each word, 4 bits for each number. English text. It is made for short personal facts, not for general document search.

MustacheOS made the vocabulary and the word vectors. No part of a different model is in the files. The training used these sources:

## Text

- FineWeb-Edu, Hugging Face. ODC-By 1.0. https://huggingface.co/datasets/HuggingFaceFW/fineweb-edu
- Synthetic-Persona-Chat, Google. CC BY 4.0. https://huggingface.co/datasets/google/Synthetic-Persona-Chat
- MASSIVE, Amazon. CC BY 4.0. https://huggingface.co/datasets/AmazonScience/massive
- Banking77, PolyAI. CC BY 4.0. https://huggingface.co/datasets/PolyAI/banking77
- CLINC150, Clinc. CC BY 3.0. https://github.com/clinc/oos-eval

We used the texts to train the vectors. We changed them (we cut them into sentences). The owners of the texts do not endorse this model.

## Models used in the training (not in the files)

- Teacher: embeddinggemma-2, Google DeepMind. Apache 2.0. https://huggingface.co/google/embeddinggemma-2
- Topics and questions: Qwen2.5-1.5B-Instruct and Qwen3-4B, Alibaba. Apache 2.0.
