# Creating Modrinth versions

The Releases page includes a version creator for site staff. Creating a release sends it to Modrinth and submits the same files and release metadata to CurseForge for review. CurseForge is configured to make the file public automatically after its review approves it.

Set these environment variables on the Django server:

- `MODRINTH_TOKEN`: a Modrinth personal access token with `VERSION_CREATE` access to the project.
- `CURSEFORGE_TOKEN`: an API token from CurseForge's author API tokens page.
- `CURSEFORGE_PROJECT_ID`: the numeric project ID shown in the CurseForge project URL.
- `CURSEFORGE_NEOFORGE_PROJECT_ID`: NeoForge project ID for the Releases page. Defaults to `1815041`.
- `CURSEFORGE_API_KEY`: CurseForge for Studios API key used to read releases and changelogs. The site falls back to `CURSEFORGE_TOKEN` if this is not set.
- `MODRINTH_PROJECT`: project ID or slug. Defaults to `moreores-plus-fabric`.

On Vercel, add the variables in Project Settings → Environment Variables and redeploy. Do not put the token in source control.

The form accepts files smaller than 500 MiB each. Vercel limits incoming requests to 4.5 MB by default, including form overhead. Changing the form limit does not bypass that limit. For larger files, use Modrinth directly or deploy the upload handler on a host that supports larger requests.

The form supports multiple files, a primary file, file types, dependencies, loaders, game versions, channels, environment, featured status, and Markdown changelogs. The Releases page can switch between Modrinth and CurseForge, including the Fabric and NeoForge CurseForge projects.
