export function selectDefaultYear(years, currentYear = new Date().getFullYear()) {
  if (!years.length) return null;
  const current = years.find((item) => item.year === currentYear);
  return current || years[0];
}

export function filterProjects(projects, keyword) {
  const query = keyword.trim().toLowerCase();
  if (!query) return projects;
  return projects.filter((project) => {
    const title = project.title.toLowerCase();
    const members = project.team_members.join(' ').toLowerCase();
    return title.includes(query) || members.includes(query);
  });
}
