import {
  BarChart3,
  FileText,
  LogOut,
  Pencil,
  Plus,
  Save,
  Trash2,
  Upload,
  Users,
  X,
} from 'lucide-react';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { api, errorMessage } from '../api/client.js';
import ConfirmModal from '../components/ConfirmModal.jsx';
import StateBlock from '../components/StateBlock.jsx';
import { useAuth } from '../state/AuthContext.jsx';

const emptyProject = {
  title: '',
  team_members: [''],
  description: '',
  website_url: '',
  video_link: '',
  is_published: false,
};

export default function AdminDashboard() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [stats, setStats] = useState({ year_count: 0, project_count: 0, published_project_count: 0 });
  const [years, setYears] = useState([]);
  const [projects, setProjects] = useState([]);
  const [selectedYearId, setSelectedYearId] = useState('');
  const [newYear, setNewYear] = useState(new Date().getFullYear());
  const [message, setMessage] = useState('');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);
  const [projectForm, setProjectForm] = useState(null);
  const [confirm, setConfirm] = useState(null);
  const [busy, setBusy] = useState(false);

  const selectedYear = useMemo(() => years.find((year) => String(year.id) === String(selectedYearId)), [years, selectedYearId]);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [statsRes, yearsRes] = await Promise.all([api.get('/management/stats/'), api.get('/management/years/')]);
      setStats(statsRes.data);
      setYears(yearsRes.data);
      setSelectedYearId((prev) => {
        if (prev && yearsRes.data.some((year) => String(year.id) === String(prev))) return prev;
        return yearsRes.data[0]?.id || '';
      });
    } catch (err) {
      setError(errorMessage(err, '관리자 데이터를 불러오지 못했습니다.'));
    } finally {
      setLoading(false);
    }
  }, []);

  const loadProjects = useCallback(async (yearId) => {
    if (!yearId) {
      setProjects([]);
      return;
    }
    try {
      const res = await api.get(`/management/projects/?year=${yearId}`);
      setProjects(res.data);
    } catch (err) {
      setError(errorMessage(err, '작품 목록을 불러오지 못했습니다.'));
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  useEffect(() => {
    loadProjects(selectedYearId);
  }, [loadProjects, selectedYearId]);

  const showMessage = (text) => {
    setMessage(text);
    setError('');
  };

  const createYear = async (event) => {
    event.preventDefault();
    setBusy(true);
    try {
      const res = await api.post('/management/years/', { year: Number(newYear), is_published: false });
      showMessage(`${res.data.year}년을 추가했습니다.`);
      await loadAll();
      setSelectedYearId(res.data.id);
    } catch (err) {
      setError(errorMessage(err, '연도를 추가하지 못했습니다.'));
    } finally {
      setBusy(false);
    }
  };

  const patchYear = async (year, data) => {
    setBusy(true);
    try {
      await api.patch(`/management/years/${year.id}/`, data);
      showMessage(`${year.year}년 공개 상태를 변경했습니다.`);
      await loadAll();
    } catch (err) {
      setError(errorMessage(err, '연도 상태를 변경하지 못했습니다.'));
    } finally {
      setBusy(false);
    }
  };

  const deleteYear = async (year) => {
    setConfirm({
      title: '연도 삭제',
      message: `${year.year}년과 해당 연도의 졸업작품 ${year.project_count || 0}개가 모두 삭제됩니다. 정말 삭제하시겠습니까?`,
      onConfirm: async () => {
        setBusy(true);
        try {
          await api.delete(`/management/years/${year.id}/`);
          setConfirm(null);
          showMessage(`${year.year}년을 삭제했습니다.`);
          await loadAll();
        } catch (err) {
          setError(errorMessage(err, '연도를 삭제하지 못했습니다.'));
        } finally {
          setBusy(false);
        }
      },
    });
  };

  const toggleProject = async (project) => {
    setBusy(true);
    try {
      const body = new FormData();
      body.append('is_published', !project.is_published ? 'true' : 'false');
      await api.patch(`/management/projects/${project.id}/`, body);
      showMessage('작품 공개 상태를 변경했습니다.');
      await Promise.all([loadProjects(selectedYearId), loadAll()]);
    } catch (err) {
      setError(errorMessage(err, '작품 상태를 변경하지 못했습니다.'));
    } finally {
      setBusy(false);
    }
  };

  const deleteProject = (project) => {
    setConfirm({
      title: '졸업작품 삭제',
      message: `"${project.title}" 작품을 삭제합니다. 업로드된 발표 자료와 영상 파일도 함께 정리됩니다.`,
      onConfirm: async () => {
        setBusy(true);
        try {
          await api.delete(`/management/projects/${project.id}/`);
          setConfirm(null);
          showMessage('작품을 삭제했습니다.');
          await Promise.all([loadProjects(selectedYearId), loadAll()]);
        } catch (err) {
          setError(errorMessage(err, '작품을 삭제하지 못했습니다.'));
        } finally {
          setBusy(false);
        }
      },
    });
  };

  const handleLogout = async () => {
    await logout();
    navigate('/admin/login', { replace: true });
  };

  return (
    <main className="admin-page">
      <aside className="admin-sidebar">
        <div>
          <p className="school-name">서울로봇고</p>
          <h1>로봇SW 전시관</h1>
        </div>
        <button className="ghost-button sidebar-logout" type="button" onClick={handleLogout}>
          <LogOut size={17} />
          로그아웃
        </button>
      </aside>

      <section className="admin-content">
        <div className="admin-topbar">
          <div>
            <p className="admin-kicker">전용 관리자 페이지</p>
            <h2>졸업작품 관리</h2>
          </div>
          <p className="admin-user">{user?.username}</p>
        </div>

        {message ? <div className="notice success">{message}</div> : null}
        {error ? <div className="notice error">{error}</div> : null}
        {loading ? <StateBlock title="관리자 데이터를 불러오는 중입니다" /> : null}

        <div className="stats-grid">
          <StatCard icon={<BarChart3 size={22} />} label="전체 연도 수" value={stats.year_count} />
          <StatCard icon={<FileText size={22} />} label="전체 졸업작품 수" value={stats.project_count} />
          <StatCard icon={<Users size={22} />} label="공개 졸업작품 수" value={stats.published_project_count} />
        </div>

        <section className="admin-section">
          <div className="section-heading">
            <h3>연도 관리</h3>
            <form className="inline-form" onSubmit={createYear}>
              <input type="number" value={newYear} onChange={(event) => setNewYear(event.target.value)} min="2000" max="2100" required />
              <button className="primary-button compact" type="submit" disabled={busy}>
                <Plus size={16} />
                연도 추가
              </button>
            </form>
          </div>
          {years.length === 0 ? <StateBlock title="등록된 연도가 없습니다" description="연도를 추가한 뒤 작품을 등록하세요." /> : null}
          <div className="admin-year-list">
            {years.map((year) => (
              <button
                key={year.id}
                type="button"
                className={String(selectedYearId) === String(year.id) ? 'admin-year active' : 'admin-year'}
                onClick={() => setSelectedYearId(year.id)}
              >
                <span>{year.year}</span>
                <small>{year.project_count || 0}개 작품</small>
              </button>
            ))}
          </div>
          {selectedYear ? (
            <div className="year-tools">
              <label className="switch-row">
                <input type="checkbox" checked={selectedYear.is_published} onChange={() => patchYear(selectedYear, { is_published: !selectedYear.is_published })} />
                {selectedYear.is_published ? '공개 중' : '비공개'}
              </label>
              <button className="danger-button compact" type="button" onClick={() => deleteYear(selectedYear)} disabled={busy}>
                <Trash2 size={16} />
                연도 삭제
              </button>
            </div>
          ) : null}
        </section>

        <section className="admin-section">
          <div className="section-heading">
            <h3>{selectedYear ? `${selectedYear.year}년 졸업작품` : '졸업작품 관리'}</h3>
            <button
              className="primary-button compact"
              type="button"
              onClick={() => setProjectForm({ mode: 'create', data: { ...emptyProject, year: selectedYearId } })}
              disabled={!selectedYearId}
            >
              <Plus size={16} />
              작품 추가
            </button>
          </div>
          {!selectedYearId ? <StateBlock title="연도를 선택하세요" description="작품은 선택한 연도 안에서 관리합니다." /> : null}
          {selectedYearId && projects.length === 0 ? <StateBlock title="등록된 작품이 없습니다" description="작품 추가 버튼으로 졸업작품을 등록하세요." /> : null}
          <div className="project-table">
            {projects.map((project) => (
              <article className="admin-project-row" key={project.id}>
                <div>
                  <h4>{project.title}</h4>
                  <p>{project.team_members.join(', ')}</p>
                  <small>{project.is_published ? '공개' : '비공개'}</small>
                </div>
                <div className="row-actions">
                  <button className="ghost-button compact" type="button" onClick={() => toggleProject(project)} disabled={busy}>
                    {project.is_published ? '비공개' : '공개'}
                  </button>
                  <button className="ghost-button compact" type="button" onClick={() => setProjectForm({ mode: 'edit', data: project })}>
                    <Pencil size={16} />
                    수정
                  </button>
                  <button className="danger-button compact" type="button" onClick={() => deleteProject(project)}>
                    <Trash2 size={16} />
                    삭제
                  </button>
                </div>
              </article>
            ))}
          </div>
        </section>
      </section>

      {projectForm ? (
        <ProjectFormModal
          formState={projectForm}
          selectedYearId={selectedYearId}
          selectedYearValue={selectedYear?.year}
          onClose={() => setProjectForm(null)}
          onSaved={async () => {
            setProjectForm(null);
            showMessage('작품을 저장했습니다.');
            await Promise.all([loadProjects(selectedYearId), loadAll()]);
          }}
        />
      ) : null}

      {confirm ? (
        <ConfirmModal
          title={confirm.title}
          message={confirm.message}
          onConfirm={confirm.onConfirm}
          onCancel={() => setConfirm(null)}
          busy={busy}
        />
      ) : null}
    </main>
  );
}

function StatCard({ icon, label, value }) {
  return (
    <article className="stat-card">
      <span>{icon}</span>
      <p>{label}</p>
      <strong>{value}</strong>
    </article>
  );
}

function ProjectFormModal({ formState, selectedYearId, selectedYearValue, onClose, onSaved }) {
  const isEdit = formState.mode === 'edit';
  const [form, setForm] = useState({
    ...emptyProject,
    ...formState.data,
    team_members: formState.data.team_members?.length ? formState.data.team_members : [''],
  });
  const [presentationFile, setPresentationFile] = useState(null);
  const [removePresentation, setRemovePresentation] = useState(false);
  const [saving, setSaving] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState('');

  const updateMember = (index, value) => {
    setForm((prev) => ({
      ...prev,
      team_members: prev.team_members.map((member, memberIndex) => (memberIndex === index ? value : member)),
    }));
  };

  const removeMember = (index) => {
    setForm((prev) => ({ ...prev, team_members: prev.team_members.filter((_, memberIndex) => memberIndex !== index) }));
  };

  const appendMember = () => {
    setForm((prev) => ({ ...prev, team_members: [...prev.team_members, ''] }));
  };

  const uploadPresentation = async () => {
    if (!presentationFile) return null;

    try {
      setProgress(10);
      const presign = await api.post('/management/uploads/presentation/presign/', {
        filename: presentationFile.name,
        content_type: presentationFile.type || 'application/octet-stream',
        size: presentationFile.size,
        year: form.year_value || selectedYearValue || new Date().getFullYear(),
      });

      setProgress(35);
      const upload = await fetch(presign.data.upload_url, {
        method: 'PUT',
        headers: presign.data.headers || { 'Content-Type': presentationFile.type || 'application/octet-stream' },
        body: presentationFile,
      });
      if (!upload.ok) throw new Error('B2 upload failed.');

      setProgress(70);
      const complete = await api.post('/management/uploads/presentation/complete/', { upload_id: presign.data.id });
      setProgress(85);
      return complete.data.id;
    } catch (err) {
      const isDirectUploadDisabled = err?.response?.status === 400 && /disabled/i.test(String(err.response.data?.detail || ''));
      if (isDirectUploadDisabled) return null;
      throw err;
    }
  };

  const submit = async (event) => {
    event.preventDefault();
    setSaving(true);
    setProgress(0);
    setError('');

    try {
      const presentationUploadId = await uploadPresentation();
      const body = new FormData();
      body.append('year', selectedYearId);
      body.append('title', form.title);
      body.append('team_members', JSON.stringify(form.team_members.map((member) => member.trim()).filter(Boolean)));
      body.append('description', form.description);
      body.append('website_url', form.website_url || '');
      body.append('video_link', form.video_link || '');
      body.append('is_published', form.is_published ? 'true' : 'false');
      if (presentationUploadId) {
        body.append('presentation_upload_id', presentationUploadId);
      } else if (presentationFile) {
        body.append('presentation_file', presentationFile);
      }
      if (removePresentation) body.append('remove_presentation_file', 'true');
      const config = {
        timeout: 10 * 60 * 1000,
        onUploadProgress: (event) => {
          if (event.total) setProgress(Math.round((event.loaded / event.total) * 100));
        },
      };
      if (isEdit) {
        await api.patch(`/management/projects/${form.id}/`, body, config);
      } else {
        await api.post('/management/projects/', body, config);
      }
      await onSaved();
    } catch (err) {
      setError(errorMessage(err, '파일 업로드 또는 저장에 실패했습니다.'));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="modal-backdrop" onMouseDown={onClose}>
      <section className="modal-panel project-form-panel" onMouseDown={(event) => event.stopPropagation()}>
        <button className="icon-button modal-close" type="button" onClick={onClose} aria-label="닫기">
          <X size={18} />
        </button>
        <h2>{isEdit ? '졸업작품 수정' : '졸업작품 추가'}</h2>
        <form className="project-form" onSubmit={submit}>
          <label>
            작품명
            <input value={form.title} onChange={(event) => setForm({ ...form, title: event.target.value })} required />
          </label>
          <div className="team-editor">
            <div className="label-row">
              <span>팀원 목록</span>
              <button className="ghost-button compact" type="button" onClick={appendMember}>
                <Plus size={15} />
                팀원 추가
              </button>
            </div>
            {form.team_members.map((member, index) => (
              <div className="member-row" key={index}>
                <input value={member} onChange={(event) => updateMember(index, event.target.value)} placeholder="팀원 이름" required />
                <button className="icon-button" type="button" onClick={() => removeMember(index)} disabled={form.team_members.length === 1} aria-label="팀원 삭제">
                  <X size={16} />
                </button>
              </div>
            ))}
          </div>
          <label>
            작품 설명
            <textarea value={form.description} onChange={(event) => setForm({ ...form, description: event.target.value })} rows="5" required />
          </label>
          <label>
            소개 사이트 URL
            <input type="url" value={form.website_url || ''} onChange={(event) => setForm({ ...form, website_url: event.target.value })} placeholder="https://example.com" />
          </label>
          <FileInput label="발표 자료 파일" hint="PDF, PPT, PPTX" icon={<Upload size={16} />} onChange={setPresentationFile} />
          {isEdit && form.presentation_url ? (
            <label className="switch-row">
              <input type="checkbox" checked={removePresentation} onChange={(event) => setRemovePresentation(event.target.checked)} />
              기존 발표 자료 삭제
              <a href={form.presentation_url} target="_blank" rel="noopener noreferrer">
                현재 파일 확인
              </a>
            </label>
          ) : null}
          <label>
            시연 영상 링크
            <input type="url" value={form.video_link || ''} onChange={(event) => setForm({ ...form, video_link: event.target.value })} placeholder="https://youtube.com/watch?v=..." />
          </label>
          <label className="switch-row">
            <input type="checkbox" checked={form.is_published} onChange={(event) => setForm({ ...form, is_published: event.target.checked })} />
            공개 작품으로 표시
          </label>
          {progress > 0 && progress < 100 ? <div className="upload-progress">업로드 {progress}%</div> : null}
          {error ? <p className="form-error">{error}</p> : null}
          <div className="modal-actions">
            <button type="button" className="ghost-button" onClick={onClose} disabled={saving}>
              취소
            </button>
            <button type="submit" className="primary-button" disabled={saving}>
              <Save size={16} />
              {saving ? '저장 중...' : '저장'}
            </button>
          </div>
        </form>
      </section>
    </div>
  );
}

function FileInput({ label, hint, icon, onChange }) {
  const [selectedFileName, setSelectedFileName] = useState('');
  const inputRef = useRef(null);
  const accept = hint === 'PDF, PPT, PPTX'
    ? '.pdf,.ppt,.pptx,application/pdf,application/vnd.ms-powerpoint,application/vnd.openxmlformats-officedocument.presentationml.presentation'
    : '.mp4,.webm,.mov,video/mp4,video/webm,video/quicktime';

  return (
    <label>
      {label}
      <span className="file-input">
        {icon}
        <input
          ref={inputRef}
          type="file"
          accept={accept}
          onChange={(event) => {
            const file = event.target.files?.[0] || null;
            setSelectedFileName(file?.name || '');
            onChange(file);
          }}
        />
        {selectedFileName ? (
          <button
            className="icon-button"
            type="button"
            aria-label="선택한 파일 제거"
            title="선택한 파일 제거"
            onClick={() => {
              if (inputRef.current) inputRef.current.value = '';
              setSelectedFileName('');
              onChange(null);
            }}
          >
            <X size={16} />
          </button>
        ) : null}
        <small>{selectedFileName || hint}</small>
      </span>
    </label>
  );
}
