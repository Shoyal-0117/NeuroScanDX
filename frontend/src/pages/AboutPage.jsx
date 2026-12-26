import Page from "../components/Page.jsx";

// From docs/results/system_test.json: recall per class, and the U-Net's own Dice score.
const RESULTS = [
  ["Glioma", "95.7%", "0.68"],
  ["Meningioma", "87.3%", "0.88"],
  ["Pituitary tumor", "99.7%", "0.82"],
  ["No tumor", "100%", "none drawn"],
];
const TEAM = [
  {
    name: "Shoyal Haldar",
    intro: [
      "Shoyal Haldar is a final-year B.Tech student of Computer Science and Engineering (Artificial Intelligence and Machine Learning) at Inderprastha Engineering College, Ghaziabad, and works mainly with Python, SQL and machine learning. Earlier projects include a review sentiment analyzer, deployed as a web service with FastAPI and Docker, and SQL queries that find fraud patterns in more than 200,000 simulated transactions.",
      "As Python Head and Technical Head of the college's ACM Student Chapter, Shoyal mentored more than 20 students in Python, Git and development tools. In 2025, Shoyal was a grand finalist at SAP Hackfest with HearMeOut, an accessibility concept that translates between speech, sign language and text.",
    ],
  },
  {
    name: "Ayaz Anwar",
    // In Ayaz's own words.
    intro: [
      "Ayaz Anwar is a final-year B.Tech student specializing in Computer Science and Engineering (Artificial Intelligence and Machine Learning) at Inderprastha Engineering College, Ghaziabad. He has a keen interest in emerging technologies, artificial intelligence, machine learning, and software development. He is particularly interested in understanding how technology can be applied to solve practical problems and improve everyday experiences.",
      "Through his academic journey and project work, he has developed an interest in research, analytical thinking, and developing technology-driven solutions. He believes in continuous learning, exploring new ideas, and applying theoretical knowledge to practical applications. His approach combines technical curiosity with a focus on creating meaningful and user-oriented solutions.",
    ],
  },
];
const LIMITS = [
  'It called 16 of 860 tumors "no tumor". All 16 were meningiomas.',
  "It can be very confident and still wrong.",
  "The outline and box can be in the wrong place, even when the tumor type is right. In 5 of 398 validation scans with a tumor, the box missed it completely.",
  "All test images come from one dataset. Results on scans from other hospitals will probably be worse.",
  "It sees one slice, not a whole scan, and no patient history.",
];

export default function AboutPage() {
  return (
    <Page title="About NeuroScanDX">
      <section className="mb-10 bg-panel px-5 py-6 lg:px-7">
        <h2>Who made it</h2>
        <p className="mt-2 max-w-prose">
          Two final-year students of Inderprastha Engineering College built NeuroScanDX as their
          8th semester project.
        </p>
        <div className="mt-6 grid gap-x-14 gap-y-8 lg:grid-cols-2">
          {TEAM.map(({ name, intro }) => (
            <article key={name} className="max-w-prose">
              <h3 className="text-xl font-bold">{name}</h3>
              {intro.map((paragraph) => (
                <p key={paragraph} className="mt-2">
                  {paragraph}
                </p>
              ))}
            </article>
          ))}
        </div>
      </section>
      <div className="grid gap-8 lg:grid-cols-[1.2fr_1fr] lg:gap-14">
        <div className="min-w-0 max-w-prose">
          <h2 className="mb-2">How it works</h2>
          <p>
            One network, an EfficientNet-B0, picks the tumor type. If it predicts a tumor, a second
            one, a U-Net, draws the outline. Both were trained on the public BRISC 2025 dataset.
          </p>
          <h2 className="mt-7">Where it goes wrong</h2>
          <ul className="mt-2 list-disc space-y-2 pl-5">
            {LIMITS.map((limit) => (
              <li key={limit}>{limit}</li>
            ))}
          </ul>
          <h2 className="mt-7">What it is for</h2>
          <p className="mt-2">
            Learning and research. It is not a medical device and must not guide treatment.
          </p>
        </div>
        <div className="min-w-0">
          <h2>Final test on 1,000 images, run once</h2>
          <p className="mt-2 text-[44px] leading-tight font-bold">94.9%</p>
          <p className="text-soft">of images got the right answer</p>
          <table className="mt-5 w-full border-collapse bg-panel">
            <thead>
              <tr className="border-b border-line text-soft">
                <th className="px-3 py-3 text-left font-semibold">Type</th>
                <th className="px-3 py-3 text-right font-semibold">Found correctly</th>
                <th className="px-3 py-3 text-right font-semibold">Outline match</th>
              </tr>
            </thead>
            <tbody>
              {RESULTS.map(([type, found, dice]) => (
                <tr key={type} className="border-b border-line last:border-0">
                  <td className="px-3 py-3">{type}</td>
                  <td className="px-3 py-3 text-right tabular-nums">{found}</td>
                  <td className="px-3 py-3 text-right tabular-nums">{dice}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="mt-3 text-soft">
            Outline match is the Dice score: 1 means the outline equals the expert's, 0 means no
            overlap. It was measured with the outline network alone.
          </p>
        </div>
      </div>
    </Page>
  );
}
