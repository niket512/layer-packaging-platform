export function HowWeRank({ onClose }: { onClose: () => void }) {
  return (
    <>
      <div className="mhead"><h2 id="bm-rank-title">How we rank manufacturers</h2><button className="close" type="button" onClick={onClose} aria-label="Close">×</button></div>
      <div className="mbody" style={{ gap: 12 }}>
        <p>No manufacturer pays to appear or to rank higher. The order comes from your filters and from what we can check about each firm.</p>
        <ol className="rank-list">
          <li><b>Can they make it?</b> A manufacturer is hidden only when something they have stated rules it out: they don't list your box type, or their stated minimum order is above your quantity. If they list no corrugated boxes, choosing a ply hides them too. Printing, finishes or ply they don't list never hide them; the card says what to ask.</li>
          <li><b>Confirmed fits come first.</b> A confirmed fit meets every filter on information they have published or told us. A likely fit hasn't stated something you filtered on, such as its minimum order. Among likely fits, those whose estimates cover more of your filters come first; on quantity, an estimate within your quantity comes before evidence of taking small orders, then no signal, then an estimate above it or signs they prefer large runs.</li>
          <li><b>Then a match score out of 100:</b>
            <ul>
              <li><b>Google rating (25):</b> pulled towards the Bengaluru average by the weight of 10 reviews, so 5.0 from 3 reviews doesn't beat 4.6 from 40, and scaled from 3.8 to 4.8 stars. Where reviews look solicited (bursts of near-identical reviews, templates, SEO phrasing), only 10 count and the rating points drop by 30%. The stars shown don't change.</li>
              <li><b>Proof of work (20):</b> photos of their own work, machines they run, a named contact, brands they've made for, a stated founding year, and strengths buyers confirm in reviews.</li>
              <li><b>Snaplogo record (15):</b> they have quoted prices to brands through us.</li>
              <li><b>Complete profile (25):</b> a stated minimum order (an estimate, or evidence they take small orders, earns less), lead time in days, payment terms and printing.</li>
              <li><b>Distance (15):</b> straight-line distance from where you deliver to their Google Maps pin; full points next door, none beyond 40 km. With no area chosen, everyone gets the same points.</li>
              <li><b>Review warnings (up to −20):</b> each warning costs 6 points; “Advance not honoured” costs 10.</li>
            </ul>
          </li>
        </ol>
        <p><b>Chips.</b> Green chips are strengths buyers describe in Google reviews; red chips are problems at least two separate reviews describe. One bad review never creates a warning, but it still appears in the profile. A dark “Startup friendly” chip means a startup said so in a review; an outlined one means their published terms suit startups (a stated minimum of 500 or less, plus design help they state or buyers confirm), and never for a maker with complaints of an advance not honoured, a review warning that they turn down small orders, or signs they prefer large runs.</p>
        <p><b>Estimates.</b> Many manufacturers don't publish their minimum order, lead time or payment terms. Where they don't, we estimate and mark the figure <b>est.</b> with a dotted underline; tap it to see the basis. Our sources, strongest first: their marketplace listings, order sizes their buyers mention, minimums they state for other box types, and what is typical for a plant of their size and kit. Estimates never hide a manufacturer. When we tested them on 23 minimums makers had stated, hiding each one in turn, 17 fell inside our range and 13 were within 2x of our figure, so treat an estimate as a starting point for your call.</p>
        <p className="note">Information comes from each manufacturer's own website, their Google listing and reviews, our calls and quotes they have sent through Snaplogo. Client names and certifications are as stated by the manufacturer. Google ratings and reviews as of December 2026.</p>
      </div>
    </>
  );
}
