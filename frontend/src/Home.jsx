import './munshi.css'

export default function Home({ replayPath }) {
  return <main className="munshi-home">
    <header className="munshi-wordmark">Munshi <span>Vendor updates in one chat</span></header>
    <section className="munshi-intro" aria-labelledby="cupboard-story">
      <div>
        <h1 id="cupboard-story">Five cupboards due tomorrow.</h1>
        <p>Verma ji is waiting on a steel coil at his small factory in Bihar. On the next order, he asks Munshi to follow up with suppliers and check Gupta’s bill.</p>
        <div className="munshi-entry-actions">
          <a className="munshi-primary" href="/play/v6">Open interactive chat</a>
          <a href={replayPath} aria-describedby="munshi-replay-notice">Open prerecorded-sample demo</a>
        </div>
        <p id="munshi-replay-notice" className="munshi-replay-notice">Starting the replay replaces the local demo history with bundled samples.</p>
      </div>
      <img src="/img/scenes/s12_coil_inside_gate.webp" alt="A steel coil on a stand beside the shop machinery" width="1536" height="864"/>
    </section>
    <nav className="munshi-legacy" aria-label="Legacy Pune demo">
      <a href="/story">Legacy Pune story</a>
      <a href="/play">Legacy Pune free play</a>
    </nav>
  </main>
}
