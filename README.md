# 서울로봇고등학교 로봇소프트웨어과 졸업작품 전시관

React/Vite 공개 사이트와 React 관리자 화면, Django REST API로 구성된 졸업작품 전시관입니다.

## 구조

```text
backend/   Django, DRF, JWT API
frontend/  Vite, React, React Router
```

## 주요 기능

- 공개 사이트: 공개 연도와 공개 작품 조회, 검색, 발표자료 열기, 소개 사이트 링크, 시연 영상 링크
- 관리자 사이트: JWT 로그인, 연도 CRUD, 작품 CRUD, 공개/비공개 전환
- 발표자료: PDF/PPT/PPTX 원본 저장
- 로컬 개발: Django multipart 업로드 지원
- 운영 배포: Backblaze B2 private bucket direct upload 지원
- 시연 영상: 파일 업로드 없이 `video_link` URL만 저장

## 로컬 실행

### Backend

```powershell
cd backend
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Backend API:

```text
http://127.0.0.1:8000/api
```

### Frontend

```powershell
cd frontend
npm install
copy .env.example .env.local
npm run dev
```

Frontend:

```text
공개 사이트: http://localhost:5173/
관리자: http://localhost:5173/admin/login
```

## 주요 API

```text
GET  /api/health/

POST /api/auth/login/
POST /api/auth/refresh/
POST /api/auth/logout/
GET  /api/auth/me/

GET    /api/public/years/
GET    /api/public/years/{year}/projects/
GET    /api/public/projects/{id}/
GET    /api/public/projects/{id}/presentation/

GET    /api/management/years/
POST   /api/management/years/
PATCH  /api/management/years/{id}/
DELETE /api/management/years/{id}/

GET    /api/management/projects/?year={year_id}
POST   /api/management/projects/
PATCH  /api/management/projects/{id}/
DELETE /api/management/projects/{id}/
GET    /api/management/projects/{id}/presentation/

POST   /api/management/uploads/presentation/presign/
POST   /api/management/uploads/presentation/complete/
DELETE /api/management/uploads/presentation/{ticket_id}/
```

## 환경 변수

Backend 예시는 [backend/.env.example](backend/.env.example)에 있습니다.

운영 backend 필수값:

```text
DEBUG=False
SECRET_KEY=<strong random secret>
DATABASE_URL=<Neon pooled connection string>
DB_CONN_MAX_AGE=0
ALLOWED_HOSTS=<backend-domain>.vercel.app
CORS_ALLOWED_ORIGINS=https://<frontend-domain>.vercel.app
CSRF_TRUSTED_ORIGINS=https://<frontend-domain>.vercel.app
ENABLE_DJANGO_ADMIN=False
SECURE_SSL_REDIRECT=False
SECURE_HSTS_SECONDS=0
SECURE_HSTS_INCLUDE_SUBDOMAINS=False
SECURE_HSTS_PRELOAD=False
STORAGE_BACKEND=b2
DIRECT_UPLOADS=True
MAX_PRESENTATION_UPLOAD_MB=50
APP_STORAGE_LIMIT_MB=9000
B2_KEY_ID=
B2_APPLICATION_KEY=
B2_BUCKET_NAME=
B2_ENDPOINT_URL=https://s3.<region>.backblazeb2.com
B2_REGION_NAME=
B2_UPLOAD_URL_EXPIRES_SECONDS=600
B2_DOWNLOAD_URL_EXPIRES_SECONDS=300
```

Frontend 예시는 [frontend/.env.example](frontend/.env.example)에 있습니다.

```text
VITE_API_BASE_URL=https://<backend-domain>.vercel.app/api
```

## Backblaze B2 설정

1. Private bucket을 생성합니다.
2. 해당 bucket에 필요한 최소 권한의 application key를 생성합니다.
3. bucket CORS에 실제 frontend Vercel 도메인과 `http://localhost:5173`을 허용합니다.
4. 허용 메서드는 `PUT`, `GET`, `HEAD`를 포함합니다.
5. 허용 헤더는 `Content-Type`, `Content-Disposition`을 포함합니다.
6. 노출 헤더는 `ETag`를 포함합니다.
7. Backblaze 콘솔에서 Caps & Alerts를 설정합니다.

운영에서는 발표자료가 `React -> B2`로 직접 업로드됩니다. Django에는 파일 본문이 들어가지 않고, 업로드 티켓과 B2 object key, 원본 파일명, MIME type, size만 저장됩니다.

## 기존 로컬 발표자료 B2 이전

먼저 dry-run으로 대상만 확인합니다.

```powershell
cd backend
.venv\Scripts\Activate.ps1
$env:STORAGE_BACKEND="b2"
$env:DIRECT_UPLOADS="True"
$env:B2_KEY_ID="<key id>"
$env:B2_APPLICATION_KEY="<application key>"
$env:B2_BUCKET_NAME="<bucket>"
$env:B2_ENDPOINT_URL="https://s3.<region>.backblazeb2.com"
$env:B2_REGION_NAME="<region>"
python manage.py migrate_presentations_to_b2 --dry-run
```

문제가 없으면 실제 이전을 실행합니다.

```powershell
python manage.py migrate_presentations_to_b2
```

만료된 미연결 업로드 티켓은 다음 명령으로 정리합니다.

```powershell
python manage.py cleanup_orphan_uploads --dry-run
python manage.py cleanup_orphan_uploads
```

## Neon PostgreSQL

1. Neon Free 프로젝트를 생성합니다.
2. pooled connection string을 복사합니다.
3. 로컬 PowerShell에서 운영 DB에 마이그레이션을 한 번 실행합니다.

```powershell
cd backend
.venv\Scripts\Activate.ps1
$env:DATABASE_URL="<Neon pooled connection string>"
$env:SECRET_KEY="<strong random secret>"
python manage.py migrate
python manage.py createsuperuser
```

Preview deployment가 production DB를 실수로 변경하지 않도록 Vercel 프로젝트별 환경 변수를 분리하세요.

## Vercel 배포

### Backend 프로젝트

```text
Root Directory: backend
Build Command: python manage.py collectstatic --noinput
```

[backend/vercel.json](backend/vercel.json)이 모든 요청을 Django WSGI 앱으로 rewrite합니다.

Backend 배포 후 다음 주소가 200을 반환하는지 확인합니다.

```text
https://<backend-domain>.vercel.app/api/health/
```

### Frontend 프로젝트

```text
Root Directory: frontend
Framework Preset: Vite
Build Command: npm run build
Output Directory: dist
```

[frontend/vercel.json](frontend/vercel.json)이 React Router 직접 접근을 위해 SPA rewrite를 처리합니다.

Frontend 환경 변수:

```text
VITE_API_BASE_URL=https://<backend-domain>.vercel.app/api
```

Backend 배포 주소가 정해진 뒤 `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS`를 실제 frontend/backend 도메인으로 교체해야 합니다.

## 검증

```powershell
cd backend
.venv\Scripts\Activate.ps1
python manage.py makemigrations --check --dry-run
python manage.py migrate
python manage.py check --deploy
python manage.py test
```

```powershell
cd frontend
npm test
npm run build
```

## 주의

- secret, Neon URL, B2 key는 Git에 포함하지 않습니다.
- Vercel Hobby, Neon Free, Backblaze 무료 한도는 변동될 수 있으므로 배포 시점에 공식 대시보드에서 다시 확인합니다.
- `APP_STORAGE_LIMIT_MB`는 무료 저장 한도보다 여유 있게 작게 설정합니다.
- PDF 변환 기능은 없습니다. PDF/PPT/PPTX 원본 파일을 그대로 저장하고 엽니다.
- 시연 영상은 파일 업로드 없이 링크만 저장합니다.
