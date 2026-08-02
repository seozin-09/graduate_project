import { ExternalLink, FileText, PlayCircle, Search } from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';
import { api, errorMessage } from '../api/client.js';
import DescriptionModal from '../components/DescriptionModal.jsx';
import StateBlock from '../components/StateBlock.jsx';
import { filterProjects, selectDefaultYear } from '../lib/archive.js';

export default function PublicArchive() {
  const [years, setYears] = useState([]);
  const [selectedYear, setSelectedYear] = useState(null);
  const [projects, setProjects] = useState([]);
  const [loadingYears, setLoadingYears] = useState(true);
  const [loadingProjects, setLoadingProjects] = useState(false);
  const [error, setError] = useState('');
  const [search, setSearch] = useState('');
  const [descriptionProject, setDescriptionProject] = useState(null);

  useEffect(() => {
    let alive = true;
    setLoadingYears(true);
    api
      .get('/public/years/')
      .then((res) => {
        if (!alive) return;
        setYears(res.data);
        const nextYear = selectDefaultYear(res.data);
        setSelectedYear(nextYear?.year || null);
      })
      .catch((err) => {
        if (alive) setError(errorMessage(err, '공개 연도 목록을 불러오지 못했습니다.'));
      })
      .finally(() => {
        if (alive) setLoadingYears(false);
      });
    return () => {
      alive = false;
    };
  }, []);

  useEffect(() => {
    if (!selectedYear) {
      setProjects([]);
      return;
    }
    let alive = true;
    setLoadingProjects(true);
    setError('');
    setSearch('');
    api
      .get(`/public/years/${selectedYear}/projects/`)
      .then((res) => {
        if (alive) setProjects(res.data);
      })
      .catch((err) => {
        if (alive) setError(errorMessage(err, '졸업작품 목록을 불러오지 못했습니다.'));
      })
      .finally(() => {
        if (alive) setLoadingProjects(false);
      });
    return () => {
      alive = false;
    };
  }, [selectedYear]);

  const filteredProjects = useMemo(() => filterProjects(projects, search), [projects, search]);

  return (
    <main className="public-page">
      <header className="public-hero">
        <div className="hero-rings" aria-hidden="true" />
        <div className="hero-inner">
          <p className="school-name">서울로봇고등학교 · 로봇소프트웨어과</p>
          <h1>졸업작품 전시관</h1>
          <p className="hero-copy">역대 졸업작품의 발표 자료, 소개 사이트, 시연 영상을 한곳에서 확인할 수 있습니다.</p>
        </div>
      </header>

      <section className="archive-shell">
        <section className="department-banner" aria-label="로봇소프트웨어과 소개">
          <img src="/department-banner.png" alt="로봇소프트웨어과 수업 및 학생 활동 모습" />
        </section>
        {loadingYears ? <StateBlock title="공개 연도를 불러오는 중입니다" /> : null}
        {error ? <StateBlock title="API 연결 실패" description={error} /> : null}
        {!loadingYears && !error && years.length === 0 ? (
          <StateBlock title="공개된 연도가 없습니다" description="관리자가 연도와 작품을 공개하면 이곳에 표시됩니다." />
        ) : null}

        {years.length > 0 ? (
          <>
            <div className="year-tabs" aria-label="연도 선택">
              {years.map((year) => (
                <button
                  type="button"
                  key={year.id}
                  className={selectedYear === year.year ? 'year-tab active' : 'year-tab'}
                  onClick={() => setSelectedYear(year.year)}
                >
                  {year.year}
                </button>
              ))}
            </div>

            <div className="search-row">
              <Search size={20} />
              <input
                type="search"
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                placeholder="작품명 또는 팀원 이름 검색"
                aria-label="작품명 또는 팀원 이름 검색"
              />
            </div>

            {loadingProjects ? <StateBlock title="졸업작품을 불러오는 중입니다" /> : null}
            {!loadingProjects && projects.length === 0 ? (
              <StateBlock title="선택한 연도에 공개 작품이 없습니다" description="다른 연도를 선택하거나 나중에 다시 확인하세요." />
            ) : null}
            {!loadingProjects && projects.length > 0 && filteredProjects.length === 0 ? (
              <StateBlock title="검색 결과가 없습니다" description="현재 선택한 연도의 작품 안에서 다시 검색하세요." />
            ) : null}

            <div className="project-grid">
              {filteredProjects.map((project) => (
                <article className="project-card" key={project.id}>
                  <div>
                    <h2>{project.title}</h2>
                    <p className="members">{project.team_members.join(', ')}</p>
                    <ProjectDescription description={project.description} onMore={() => setDescriptionProject(project)} />
                  </div>
                  <div className="card-actions">
                    {project.presentation_url ? (
                      <a className="outline-button" href={project.presentation_url} target="_blank" rel="noopener noreferrer">
                        <FileText size={17} />
                        PPT/PDF 보기
                      </a>
                    ) : null}
                    {project.website_url ? (
                      <a className="outline-button" href={project.website_url} target="_blank" rel="noopener noreferrer">
                        <ExternalLink size={17} />
                        소개 사이트
                      </a>
                    ) : null}
                    {project.video_link ? (
                      <a className="outline-button" href={project.video_link} target="_blank" rel="noopener noreferrer">
                        <PlayCircle size={17} />
                        시연 영상
                      </a>
                    ) : null}
                  </div>
                </article>
              ))}
            </div>
          </>
        ) : null}
      </section>

      {descriptionProject ? (
        <DescriptionModal
          title={descriptionProject.title}
          description={descriptionProject.description}
          onClose={() => setDescriptionProject(null)}
        />
      ) : null}
    </main>
  );
}

function ProjectDescription({ description, onMore }) {
  const descriptionRef = useRef(null);
  const [isTruncated, setIsTruncated] = useState(false);

  useEffect(() => {
    const element = descriptionRef.current;
    if (!element) return undefined;

    const checkTruncation = () => {
      setIsTruncated(element.scrollWidth > element.clientWidth || element.scrollHeight > element.clientHeight + 1);
    };

    checkTruncation();
    if (typeof ResizeObserver === 'undefined') return undefined;

    const observer = new ResizeObserver(checkTruncation);
    observer.observe(element);
    return () => observer.disconnect();
  }, [description]);

  return (
    <>
      <p ref={descriptionRef} className="description">{description}</p>
      {isTruncated ? (
        <button className="text-button" type="button" onClick={onMore}>
          더보기
        </button>
      ) : null}
    </>
  );
}
