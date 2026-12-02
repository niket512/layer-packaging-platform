import { Get3 } from "./bits";

const WEIGHTS: [string, string][] = [
  ["Google rating · 25", "Adjusted for the number of reviews, so a 5.0 from 3 reviews does not beat a 4.6 from 40. Where reviews look solicited, only 10 count and the rating points drop by 30%. The star rating shown does not change."],
  ["Proof of work · 20", "Their own photos, machines, a named owner, client brands, year founded, and strengths that buyers confirm in reviews."],
  ["Quoted through Snaplogo · 15", "They have sent a quote to a brand through us."],
  ["Complete profile · 25", "Minimum order, lead time, payment terms and printing are stated. An estimate earns a few points."],
  ["Distance · 15", "From your delivery area. If you have not chosen one, every maker gets half."],
  ["Deductions · up to 20", "Each review warning costs 6 points. “Advance not honoured” costs 10."],
];

export function HowWeRank({ quoteHref }: { quoteHref: string }) {
  return (
    <>
      <div className="pagehead"><h1 id="bm-h1" tabIndex={-1}>How we rank manufacturers</h1><p>We rank on what we can check. Nobody pays to move up, and we do not use our own call list.</p></div>
      <div className="pcols" style={{ gridTemplateColumns: "minmax(0,1fr)", paddingBottom: 24 }}>
        <div className="prose">
          <h2>Who you see</h2>
          <p>A manufacturer is hidden only when something they have stated rules it out: they don't list the box type you chose, or their stated minimum order is above your quantity. If they don't list the printing, finish or board strength you chose, they stay in the list as a likely fit and the card says what to ask. An estimate never hides anyone.</p>
          <h2>Where the facts come from</h2>
          <p>Each profile is built from the maker's own website, their Google listing and reviews, and what they told us on calls or in quotes to Snaplogo brands. Every figure shows its source. Our summaries are marked as ours.</p>
          <h2>The order</h2>
          <ul><li><b>Confirmed fits</b> first. Everything they have stated meets every filter.</li><li><b>Likely fits</b> whose estimates say they qualify.</li><li><b>Other likely fits.</b> Each card says what is missing or not listed.</li></ul>
          <p>Inside each group, the match score decides the order, unless you sort by distance, rating or lowest minimum order.</p>
          <h2>The match score, out of 100</h2>
        </div>
        <div className="rankgrid">{WEIGHTS.map(([h, p]) => <div key={h} className="box"><h3>{h}</h3><p>{p}</p></div>)}</div>
        <div className="prose" style={{ marginTop: 18 }}>
          <h2>What we do not use</h2>
          <p>Paid placement. And the priority we gave makers when building our own call list, which favoured young, under-used makers that suit our onboarding but not necessarily you.</p>
          <h2>Estimates</h2>
          <p>A figure marked “est.” with a dotted underline is ours. Hover or tap it to see what it is based on and the likely range. A stated figure always replaces an estimate. We estimate minimum order from the strongest evidence we have: a marketplace listing by the same maker, order sizes buyers say were accepted or turned down, their own minimum for a similar box, and finally the typical minimum for a plant of that size. Lead time, year founded, printing and board strength follow the same idea.</p>
          <h2>Review chips and warnings</h2>
          <ul>
            <li>A chip or warning needs at least 2 separate reviews saying it. “Startup friendly” and “Takes small orders” can come from 1 detailed review.</li>
            <li>One bad review never creates a warning. It still shows on the profile under complaints.</li>
            <li>A burst of near-identical reviews on the same day counts as one.</li>
            <li>A review that contradicts a chip cancels it.</li>
            <li>Every quote is checked word for word against the review.</li>
            <li>A dark “Startup friendly” chip means a startup said so in a review. An outlined one means their stated terms suit startups: a minimum of 500 or less, plus design help. A maker never gets it if a buyer complained of paying an advance and not receiving the order.</li>
          </ul>
          <h2>What we do not verify</h2>
          <p>Client lists, “ISO certified” and “since 1998” are shown as the manufacturer states them, and certifications are marked “(claimed)”.</p>
        </div>
        <Get3 href={quoteHref} />
      </div>
    </>
  );
}
