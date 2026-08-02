export default function StateBlock({ title, description }) {
  return (
    <div className="state-block">
      <h2>{title}</h2>
      {description ? <p>{description}</p> : null}
    </div>
  );
}
