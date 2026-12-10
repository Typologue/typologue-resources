# Reference Articles for Wireframes

These UTF-8 text fixtures preserve the complete Aozora Bunko source files, including their original ruby notation, bibliographic notes, digitization credits, and source notices. The only conversion is from the source encoding and line endings to UTF-8 and LF. They support design and verification. Production language packs retain their separate distribution policy. [Aozora Bunko file use guidelines](https://www.aozora.gr.jp/guide/kijyunn.html)

| Local reference | Source edition | Use in the wireframes |
| --- | --- | --- |
| [I Am a Cat](soseki-i-am-a-cat.txt) | Natsume Soseki, Aozora Bunko text file 789, edition sourced from Chikuma Bunko. [Catalog card](https://www.aozora.gr.jp/cards/000148/card789.html), [source text archive](https://www.aozora.gr.jp/cards/000148/files/789_ruby_5639.zip). | The opening two sentences supply the practice, article overview, and review excerpt. Chapter one also supplies the adjustable long-work preview. |
| [The Cat Office](miyazawa-the-cat-office.txt) | Kenji Miyazawa, Aozora Bunko text file 464, edition sourced from Chikuma Bunko. [Catalog card](https://www.aozora.gr.jp/cards/000081/card464.html), [source text archive](https://www.aozora.gr.jp/cards/000081/files/464_ruby_19940.zip). | The opening paragraph provides a second independently attested occurrence of the animal noun for cross-article review. |

The mockups show an excerpt rather than the entire work. Source quotations omit ruby markup in their base text, and source readings are available separately. The brief summary, Chinese and English translations, grammar explanations, and sample note are editorial design fixtures based on these excerpts. Timings, storage sizes, and import states illustrate the interface.

The Linux 0.1.4 pack compiler also imports both complete files for practice. It keeps these fixture files intact and creates a separately checksummed work payload with normalized source text, chapter and paragraph boundaries, sentence rows, and typing units. Compiled format and verification (`typologue-docs: content/design/architecture/runtime-and-language-packs.md#complete-source-works-and-saved-portions`)

The related location expressions in the language-elements mockup follow the [Japan Foundation Irodori grammar reference](https://www.irodori.jpf.go.jp/assets/data/Grammar_all.pdf#page=23). They are presented as related terms. The occurrence of ここ in the passage comes from *The Cat Office*.

## Long-work preview excerpt

The portion previews show consecutive sentences across a paragraph break in chapter one. The table records the displayed source text and sentence-aligned editorial Chinese rendering. The illustrated draft extends its start backward to reread the first selected sentence. The two selected sentences total 58 characters, including punctuation, and the time estimate is illustrative. The example learner uses Chinese and English as reference languages for Japanese and has selected Chinese for the current preview. [I Am a Cat](soseki-i-am-a-cat.txt)

| Role | Japanese source | Chinese rendering |
| --- | --- | --- |
| Earlier context | その上今までの所とは違って無暗に明るい。 | 而且这里和先前待的地方不同，亮得出奇。 |
| Earlier context | 眼を明いていられぬくらいだ。 | 亮得几乎睁不开眼。 |
| Selected, rereading | はてな何でも容子がおかしいと、のそのそ這い出して見ると非常に痛い。 | 咦，总觉得不对劲。我慢吞吞地爬出去，疼得厉害。 |
| Selected | 吾輩は藁の上から急に笹原の中へ棄てられたのである。 | 我原先还在稻草上，转眼就被扔进了矮竹丛。 |
| Later context | ようやくの思いで笹原を這い出すと向うに大きな池がある。 | 好不容易爬出矮竹丛，前面有个大池塘。 |
| Later context | 吾輩は池の前に坐ってどうしたらよかろうと考えて見た。 | 我坐在池塘边，想接下来该怎么办。 |
