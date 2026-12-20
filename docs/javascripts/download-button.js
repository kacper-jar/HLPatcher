document$.subscribe(() => {
  const button = document.querySelector(".download-button")
  if (!button) return

  fetch("https://api.github.com/repos/kacper-jar/HLPatcher/releases/latest")
    .then(response => response.ok ? response.json() : Promise.reject(response.status))
    .then(release => {
      button.href = release.assets.find(asset => asset.name.endsWith(".zip")).browser_download_url
      button.append(` ${release.tag_name}`)
    })
    .catch(() => {})
})
