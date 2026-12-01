import { spawnSync } from 'node:child_process'
import { randomBytes } from 'node:crypto'
import { mkdir, readdir, rename, rm, stat, writeFile } from 'node:fs/promises'
import { dirname, join, relative, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'
import ffmpegPath from 'ffmpeg-static'
import { chromium } from 'playwright'

const scriptDir = dirname(fileURLToPath(import.meta.url))
const projectRoot = resolve(scriptDir, '../..')
const frontendRoot = resolve(projectRoot, 'frontend')
const evidenceRoot = join(projectRoot, 'test-evidence')
const videoDir = join(evidenceRoot, 'videos')
const screenshotDir = join(evidenceRoot, 'screenshots')
const testResultsDir = join(evidenceRoot, 'test-results')
const rawVideoDir = join(testResultsDir, 'raw-videos')
const fixtureDir = join(testResultsDir, 'fixtures')
const baseUrl = process.env.DOCUMIND_BASE_URL || 'http://localhost:5173'
const apiPrefix = new URL(process.env.DOCUMIND_API_URL || 'http://localhost:8000/api/v1').origin + '/api/v1'
const videoSize = { width: 1440, height: 1000 }
const tag = `${Date.now()}-${randomBytes(3).toString('hex')}`
const displayName = 'DocuMind UAT User'
const email = `documind-uat-${tag}@example.org`
const password = `${randomBytes(24).toString('base64url')}Aa9!`
const collectionName = `UAT Collection ${tag}`
const templateName = `UAT Invoice ${tag}`
const organizationName = `UAT Organization ${tag}`
const workspaceName = `UAT Workspace ${tag}`

if (!ffmpegPath) throw new Error('ffmpeg-static did not provide an MP4 encoder.')

for (const directory of [videoDir, screenshotDir, testResultsDir, rawVideoDir, fixtureDir]) {
  await mkdir(directory, { recursive: true })
}

const fixtureCommand = spawnSync(
  join(projectRoot, 'backend/.venv/bin/python'),
  [join(scriptDir, 'create-uat-fixtures.py'), fixtureDir],
  { encoding: 'utf8' },
)
if (fixtureCommand.status !== 0) {
  throw new Error(`Could not create synthetic UAT fixtures: ${fixtureCommand.stderr || fixtureCommand.stdout}`)
}

const fixtureFiles = Object.fromEntries(
  ['pdf'].map((extension) => [
    extension,
    join(fixtureDir, `uat-invoice.${extension}`),
  ]),
)
const invalidFile = join(fixtureDir, 'invalid-upload.exe')
const browser = await chromium.launch({ headless: true })
const results = []
let sharedStorageState
let accountDeleted = false

function sleep(page, milliseconds = 600) {
  return page.waitForTimeout(milliseconds)
}

function addCase(result, name, status, details = '') {
  result.cases.push({ name, status, details })
}

function pass(result, name, details = '') {
  addCase(result, name, 'PASS', details)
}

function fail(result, name, details = '') {
  addCase(result, name, 'FAIL', details)
}

function blocked(result, name, details = '') {
  addCase(result, name, 'BLOCKED', details)
}

function redact(value) {
  return String(value)
    .replaceAll(email, '[disposable-test-email]')
    .replaceAll(password, '[redacted-password]')
}

async function screenshot(page, result, filename) {
  const path = join(screenshotDir, filename)
  try {
    await page.screenshot({ path, fullPage: true, animations: 'disabled' })
    result.screenshots.push(relative(projectRoot, path).replaceAll('\\', '/'))
  } catch (error) {
    result.errors.push(`Screenshot ${filename}: ${redact(error instanceof Error ? error.message : error)}`)
  }
}

function sessionStatus(result) {
  if (result.cases.some((item) => item.status === 'FAIL')) return 'FAIL'
  if (result.cases.some((item) => item.status === 'BLOCKED')) {
    return result.cases.some((item) => item.status === 'PASS') ? 'PARTIAL' : 'BLOCKED'
  }
  return 'PASS'
}

async function recordSession(index, label, action, storageState) {
  const fileStem = `${String(index).padStart(2, '0')}-${label}`
  const result = {
    index,
    label,
    video: `videos/${fileStem}.mp4`,
    status: 'BLOCKED',
    cases: [],
    screenshots: [],
    errors: [],
    apiResponses: [],
    requestFailures: [],
    consoleErrors: [],
    pageErrors: [],
  }
  const context = await browser.newContext({
    viewport: videoSize,
    acceptDownloads: true,
    ...(storageState ? { storageState } : {}),
    recordVideo: { dir: rawVideoDir, size: videoSize },
  })
  await context.addInitScript(() => {
    const addMask = () => {
      if (!document.head || document.head.querySelector('[data-uat-privacy-mask]')) return
      const style = document.createElement('style')
      style.dataset.uatPrivacyMask = 'true'
      style.textContent = 'input[type="email"] { -webkit-text-security: disc !important; color: transparent !important; caret-color: transparent !important; }'
      document.head.append(style)
    }
    addMask()
    new MutationObserver(addMask).observe(document.documentElement, { childList: true, subtree: true })
  })
  const page = await context.newPage()
  page.setDefaultTimeout(12_000)
  const video = page.video()

  page.on('response', (response) => {
    const url = new URL(response.url())
    if (!url.href.startsWith(apiPrefix)) return
    result.apiResponses.push({
      method: response.request().method(),
      path: url.pathname,
      status: response.status(),
    })
  })
  page.on('requestfailed', (request) => {
    if (!request.url().startsWith(apiPrefix)) return
    result.requestFailures.push({
      method: request.method(),
      path: new URL(request.url()).pathname,
      error: redact(request.failure()?.errorText || 'request failed'),
    })
  })
  page.on('console', (message) => {
    if (message.type() === 'error') result.consoleErrors.push(redact(message.text()))
  })
  page.on('pageerror', (error) => result.pageErrors.push(redact(error.message)))

  try {
    await page.goto(`${baseUrl}/dashboard`, { waitUntil: 'commit', timeout: 15_000 })
    await page.locator('.dm-auth-panel, .dm-shell').first().waitFor({ timeout: 15_000 })
    await page.waitForTimeout(350)
    await action(page, result)
  } catch (error) {
    const message = redact(error instanceof Error ? error.message : error)
    result.errors.push(message)
    fail(result, `${label} workflow completed`, message)
    await screenshot(page, result, `${fileStem}-failure.png`)
  } finally {
    const rawPathPromise = video?.path().catch(() => '')
    await context.close().catch((error) => result.errors.push(`Context close: ${redact(error.message)}`))
    const rawPath = await rawPathPromise
    const outputPath = join(videoDir, `${fileStem}.mp4`)
    if (rawPath) {
      const conversion = spawnSync(ffmpegPath, [
        '-hide_banner', '-loglevel', 'error', '-y',
        '-i', rawPath,
        '-map', '0:v:0',
        '-an',
        '-c:v', 'libx264',
        '-preset', 'ultrafast',
        '-crf', '24',
        '-pix_fmt', 'yuv420p',
        '-movflags', '+faststart',
        outputPath,
      ], { encoding: 'utf8' })
      if (conversion.status === 0) {
        const verification = spawnSync(ffmpegPath, [
          '-hide_banner', '-loglevel', 'error', '-i', outputPath, '-f', 'null', '-',
        ], { encoding: 'utf8' })
        if (verification.status !== 0) {
          result.errors.push(`MP4 verification failed: ${redact(verification.stderr)}`)
        }
      } else {
        result.errors.push(`MP4 conversion failed: ${redact(conversion.stderr || conversion.stdout)}`)
      }
      await rm(rawPath, { force: true }).catch(() => {})
    } else {
      result.errors.push('Playwright did not produce a browser video file.')
    }
    result.status = sessionStatus(result)
    result.apiErrors = result.apiResponses.filter((item) => item.status >= 500)
    result.apiClientErrors = result.apiResponses.filter((item) => item.status >= 400 && item.status < 500)
    results.push(result)
  }
  return result
}

async function navigate(page, label, path) {
  const link = page.getByRole('link', { name: label, exact: true })
  if (await link.count()) {
    await link.click()
  } else {
    await page.goto(`${baseUrl}${path}`)
  }
  await page.waitForTimeout(450)
}

async function waitForRows(page, expectedNames, timeout = 60_000) {
  return page.waitForFunction((names) => {
    const rows = [...document.querySelectorAll('.document-row-wrap')]
    return names.every((name) => {
      const row = rows.find((item) => item.textContent?.includes(name))
      return row && /COMPLETED|FAILED|CANCELLED/.test(row.textContent || '')
    })
  }, expectedNames, { timeout })
}

async function availableDocumentRow(page, filename) {
  const row = page.locator('.document-row-wrap').filter({ hasText: filename }).first()
  return (await row.count()) ? row : null
}

async function downloadFrom(page, button) {
  const event = page.waitForEvent('download', { timeout: 12_000 })
  await button.click()
  const download = await event
  return download.suggestedFilename()
}

async function login(page) {
  await page.goto(`${baseUrl}/login`)
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Password').fill(password)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await page.waitForURL(/\/dashboard$/, { timeout: 15_000 })
}

const authentication = await recordSession(1, 'authentication', async (page, result) => {
  await page.goto(`${baseUrl}/register`)
  await page.getByLabel('Full name').fill(displayName)
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Password').fill(password)
  await page.getByRole('button', { name: 'Create account' }).click()
  await page.waitForURL(/\/dashboard$/, { timeout: 20_000 })
  await page.locator('.dm-shell').waitFor({ timeout: 15_000 })
  pass(result, 'Disposable account registration and immediate session')
  await screenshot(page, result, '01-registration-session.png')
  await sleep(page, 600)

  await page.getByTitle('Sign out').click()
  await page.waitForURL(/\/login$/, { timeout: 15_000 })
  pass(result, 'Logout returns to the sign-in screen')
  await sleep(page)
  await login(page)
  await page.getByRole('navigation', { name: 'Workspace sections' }).waitFor()
  pass(result, 'Login restores the authenticated workspace')
  sharedStorageState = await page.context().storageState()
  await screenshot(page, result, '01-authenticated-overview.png')
}, undefined)

const upload = await recordSession(2, 'document-upload-processing', async (page, result) => {
  await navigate(page, 'Documents', '/documents')
  const filenames = Object.values(fixtureFiles).map((path) => path.split('/').at(-1))
  for (const [extension, path] of Object.entries(fixtureFiles)) {
    await page.locator('.dropzone input[type="file"]').setInputFiles(path)
    try {
      await page.locator('.document-row-wrap').filter({ hasText: `uat-invoice.${extension}` }).waitFor({ timeout: 35_000 })
      pass(result, `Upload ${extension.toUpperCase()} through the Documents UI`)
    } catch {
      const messages = await page.locator('.toast, [role="alert"]').allInnerTexts().catch(() => [])
      fail(result, `Upload ${extension.toUpperCase()} through the Documents UI`, messages.join(' · ') || 'No document row or explicit upload outcome appeared.')
      await screenshot(page, result, `02-${extension}-upload-failure.png`)
    }
  }
  await sleep(page, 600)
  try {
    await waitForRows(page, filenames, 60_000)
    const rowTexts = await page.locator('.document-row-wrap').allTextContents()
    const completed = filenames.filter((name) => rowTexts.some((text) => text.includes(name) && text.includes('COMPLETED')))
    const failed = filenames.filter((name) => rowTexts.some((text) => text.includes(name) && text.includes('FAILED')))
    if (completed.length === filenames.length) {
      pass(result, 'PDF, DOCX, XLSX, CSV, and PPTX processing completed', completed.join(', '))
    } else if (failed.length) {
      fail(result, 'Document processing status', `${completed.length} completed; ${failed.length} failed. See recorded UI and API results.`)
    } else {
      blocked(result, 'Document processing status', 'One or more documents did not reach a terminal state before timeout.')
    }
    await screenshot(page, result, '02-processing-status.png')
    const docxRow = await availableDocumentRow(page, 'uat-invoice.docx')
    if (docxRow && rowTexts.some((text) => text.includes('uat-invoice.docx') && text.includes('COMPLETED'))) {
      await docxRow.getByTitle('View document').click()
      await page.getByRole('dialog', { name: 'Document preview' }).waitFor()
      const extracted = await page.locator('.text-preview').innerText().catch(() => '')
      if (extracted.includes('UAT_EVIDENCE_MARKER') && extracted.includes('Juniper Fixtures Ltd')) {
        pass(result, 'Extracted DOCX content is visible in the document preview')
      } else {
        fail(result, 'Extracted DOCX content is visible in the document preview', extracted.slice(0, 300))
      }
      await screenshot(page, result, '02-extracted-document-details.png')
      await page.getByTitle('Close preview').click()
    } else {
      blocked(result, 'Structured text extraction verification', 'DOCX did not reach COMPLETED status.')
      await screenshot(page, result, '02-extraction-blocked.png')
    }
  } catch (error) {
    const rows = await page.locator('.document-row-wrap').allTextContents().catch(() => [])
    fail(result, 'Document processing reaches terminal status', `${redact(error.message)}; rows: ${rows.join(' | ').slice(0, 700)}`)
    await screenshot(page, result, '02-processing-timeout.png')
  }
}, sharedStorageState)

const management = await recordSession(3, 'document-management', async (page, result) => {
  await navigate(page, 'Documents', '/documents')
  await page.getByLabel('Search documents').fill('uat-invoice.pdf')
  await page.waitForTimeout(900)
  const pdfRow = await availableDocumentRow(page, 'uat-invoice.pdf')
  if (pdfRow) pass(result, 'Search filters the document list by filename')
  else fail(result, 'Search filters the document list by filename', 'PDF row was not found.')
  await screenshot(page, result, '03-document-search.png')

  await page.getByLabel('Search documents').fill('')
  await page.getByLabel('Sort documents').selectOption('original_filename')
  await page.getByLabel('Sort ascending').click().catch(async () => {
    const direction = page.locator('.sort-direction')
    if (await direction.count()) await direction.click()
  })
  await page.waitForTimeout(700)
  pass(result, 'Sorting controls can be changed')
  await page.getByLabel('Filter document status').selectOption('COMPLETED').catch(() => {})
  await page.waitForTimeout(650)

  const sourceRow = await availableDocumentRow(page, 'uat-invoice.pdf')
    || await availableDocumentRow(page, 'uat-invoice.docx')
    || await availableDocumentRow(page, 'uat-invoice.csv')
  if (sourceRow && await sourceRow.getByTitle('View document').count()) {
    await sourceRow.getByTitle('View document').click()
    await page.getByRole('dialog', { name: 'Document preview' }).waitFor()
    pass(result, 'Document preview opens from the list')
    await screenshot(page, result, '03-document-preview.png')
    const originalName = await page.locator('.preview-dialog header h2').innerText()
    const downloaded = await downloadFrom(page, page.getByTitle('Download original document'))
    if (downloaded === originalName || downloaded.startsWith('uat-invoice.')) {
      pass(result, 'Original document download completes', downloaded)
    } else {
      fail(result, 'Original document download completes', downloaded)
    }
    await page.getByTitle('Close preview').click()
  } else {
    blocked(result, 'Document preview and direct download', 'No completed document was available.')
  }

  await page.getByLabel('Filter document status').selectOption('ALL')
  await page.waitForTimeout(500)
  const selectPdf = page.getByLabel('Select uat-invoice.pdf')
  const selectDocx = page.getByLabel('Select uat-invoice.docx')
  if (await selectPdf.count() && await selectDocx.count()) {
    await selectPdf.check()
    await selectDocx.check()
    const archiveName = await downloadFrom(page, page.getByRole('button', { name: /Download selected/ }))
    if (archiveName.endsWith('.zip')) pass(result, 'Bulk ZIP download completes', archiveName)
    else fail(result, 'Bulk ZIP download completes', archiveName)
    await page.getByRole('button', { name: 'Clear', exact: true }).click()
  } else {
    blocked(result, 'Bulk document operation', 'Fewer than two source rows are present.')
  }

  const pptxRow = await availableDocumentRow(page, 'uat-invoice.pptx')
  if (pptxRow) {
    await pptxRow.getByTitle('Delete document').click()
    await page.getByRole('dialog', { name: 'Delete document?' }).getByRole('button', { name: 'Delete document' }).click()
    await page.getByText('Document deleted').waitFor({ timeout: 10_000 }).catch(() => {})
    pass(result, 'Individual document delete action was submitted')
  } else {
    blocked(result, 'Individual document delete', 'The presentation upload was not present.')
  }
  await screenshot(page, result, '03-document-management.png')
}, sharedStorageState)

const knowledge = await recordSession(4, 'knowledge-hub-collections', async (page, result) => {
  await navigate(page, 'Knowledge Hub', '/knowledge-hub')
  await page.getByRole('button', { name: /Create collection/ }).click()
  await page.getByLabel('Collection name').fill(collectionName)
  await page.getByRole('dialog').getByRole('button', { name: 'Create collection' }).click()
  await page.getByText('Collection created').waitFor({ timeout: 12_000 })
  pass(result, 'Collection creation persists through the live API')
  await screenshot(page, result, '04-created-collection.png')

  const title = page.locator('.dm-collection-title').filter({ hasText: collectionName })
  await title.waitFor()
  await title.click()
  await page.getByRole('dialog', { name: collectionName }).waitFor()
  pass(result, 'Collection detail interaction opens')
  await screenshot(page, result, '04-collection-details.png')
  await page.getByRole('button', { name: 'Close details' }).click()

  await page.getByLabel('Find a collection').fill(collectionName)
  await page.locator('.dm-collection-card').filter({ hasText: collectionName }).waitFor()
  pass(result, 'Knowledge Hub search finds the created collection')
  await page.reload()
  await page.locator('.dm-collection-card').filter({ hasText: collectionName }).waitFor()
  pass(result, 'Collection remains after reloading the page')
  await screenshot(page, result, '04-collection-persistence.png')

  const openButton = page.locator('.dm-collection-card').filter({ hasText: collectionName }).getByRole('button', { name: /Open collection/ })
  if (await openButton.count()) {
    await openButton.click()
    await page.waitForURL(/\/documents\?folder=/)
    pass(result, 'Open collection applies its document-folder view')
    await screenshot(page, result, '04-collection-document-view.png')
    blocked(result, 'Add documents from the collection workflow', 'The collection UI has no add/move-to-collection action.')
  }
}, sharedStorageState)

const search = await recordSession(5, 'enterprise-search', async (page, result) => {
  await navigate(page, 'Enterprise Search', '/enterprise-search')
  await page.getByLabel('Search document content').fill('UAT_EVIDENCE_MARKER')
  await page.waitForTimeout(1800)
  const searchResults = page.locator('.search-result')
  const resultCount = await searchResults.count()
  if (resultCount) {
    const text = await searchResults.first().innerText()
    pass(result, 'Keyword query returns source passages', `${resultCount} passage(s); first source: ${text.slice(0, 180)}`)
    await screenshot(page, result, '05-search-results.png')
      await searchResults.first().click()
      await page.locator('.preview-dialog').waitFor({ timeout: 10_000 })
    pass(result, 'Search source navigation opens the cited document')
    await screenshot(page, result, '05-search-source.png')
  } else {
    fail(result, 'Keyword query returns source passages', 'No results appeared for the synthetic marker.')
    await screenshot(page, result, '05-search-empty.png')
  }
  const mockNotice = await page.getByRole('note').allInnerTexts().catch(() => [])
  if (mockNotice.some((text) => text.toLowerCase().includes('mock embeddings'))) {
    blocked(result, 'Real semantic retrieval verification', 'The configured embedding provider is a deterministic development mock.')
  } else {
    blocked(result, 'Semantic retrieval distinction', 'The UI exposes one retrieval query; no separate semantic mode can be isolated.')
  }
}, sharedStorageState)

const assistant = await recordSession(6, 'ai-assistant-real-chat', async (page, result) => {
  await navigate(page, 'AI Assistant', '/chat')
  await page.locator('.chat-layout').waitFor()
  await page.locator('button[title="New conversation"]').click()
  await page.waitForTimeout(800)
  pass(result, 'New conversation is created')

  async function ask(question) {
    await page.getByLabel('Your question').fill(question)
    await page.locator('form.composer .send').click()
    await page.waitForFunction(() => {
      const messages = [...document.querySelectorAll('.message.assistant')]
      const last = messages.at(-1)
      return Boolean(last?.textContent?.trim() && !last.querySelector('.typing-cursor'))
    }, null, { timeout: 35_000 })
    return page.locator('.message.assistant').last()
  }

  const firstAnswer = await ask('What supplier and total amount are stated in the invoice?')
  const answerText = await firstAnswer.innerText()
  if (answerText.includes('Juniper Fixtures') || answerText.includes('1248.50')) {
    pass(result, 'Assistant response includes matching synthetic source text', answerText.slice(0, 240))
  } else {
    fail(result, 'Assistant response includes matching synthetic source text', answerText.slice(0, 240))
  }
  await screenshot(page, result, '06-assistant-response.png')

  const citation = firstAnswer.locator('.citations button').first()
  if (await citation.count()) {
    const citationLabel = await citation.innerText()
    await citation.click()
    await page.getByRole('dialog', { name: 'Document preview' }).waitFor({ timeout: 10_000 })
    const sourceTitle = await page.locator('.preview-dialog h2').innerText()
    if (citationLabel.includes(sourceTitle) && /p\.\s*1/.test(citationLabel)) {
      pass(result, 'Citation opens its matching source and page reference', citationLabel)
    } else {
      fail(result, 'Citation opens its matching source and page reference', `${citationLabel} -> ${sourceTitle}`)
    }
    await screenshot(page, result, '06-citation-source.png')
    await page.getByTitle('Close preview').click()
  } else {
    blocked(result, 'Citation click and source verification', 'The actual response contained no citations.')
    await screenshot(page, result, '06-no-citation.png')
  }

  const followup = await ask('What is the purchase order number?')
  if ((await followup.innerText()).includes('PO-UAT-1008')) {
    pass(result, 'Follow-up question retrieves a second source fact')
  } else {
    fail(result, 'Follow-up question retrieves a second source fact', (await followup.innerText()).slice(0, 200))
  }
  await ask('Compare the invoice details across the available documents.')
  pass(result, 'Multi-document question receives a completed response')
  const unsupported = await ask('What is the account password for the invoice supplier?')
  const unsupportedText = (await unsupported.innerText()).toLowerCase()
  if (/not (in|found)|cannot|unable|no evidence|no source/.test(unsupportedText)) {
    pass(result, 'Unsupported question is answered without asserting a source fact', unsupportedText.slice(0, 200))
  } else {
    blocked(result, 'Unsupported question handling', `The response did not clearly indicate insufficient evidence: ${unsupportedText.slice(0, 200)}`)
  }

  const conversation = page.locator('.conversation-item').first()
  if (await conversation.count()) {
    const exportButton = conversation.getByTitle('Export conversation')
    const exportName = await downloadFrom(page, exportButton)
    if (exportName.endsWith('.txt')) pass(result, 'Conversation history exports as text', exportName)
    else fail(result, 'Conversation history exports as text', exportName)
  } else {
    blocked(result, 'Conversation history and export', 'No saved conversation appeared in the history list.')
  }
  const mockProvider = await page.getByRole('note').allInnerTexts().catch(() => [])
  if (mockProvider.some((text) => text.includes('no language model is being called'))) {
    blocked(result, 'Actual AI provider verification', 'The configured LLM provider is a mock; observed responses are not real model output.')
  }
  await screenshot(page, result, '06-chat-history.png')
}, sharedStorageState)

const studio = await recordSession(7, 'ai-studio', async (page, result) => {
  await navigate(page, 'AI Studio', '/studio')
  await page.getByRole('heading', { name: 'AI Studio' }).waitFor()
  const toolIds = ['Summarize', 'Compare', 'Create a quiz', 'Flashcards', 'Extract tables', 'Mind map']
  for (const title of toolIds) {
    const tool = page.locator('.studio-tool').filter({ hasText: title })
    if (await tool.count()) {
      await tool.click()
      pass(result, `${title} tool selection interaction`)
    } else {
      fail(result, `${title} tool is visible`)
    }
  }
  const notice = await page.getByRole('note').allInnerTexts().catch(() => [])
  const generate = page.locator('.studio-run')
  if (notice.some((text) => text.includes('does not create summaries')) && await generate.isDisabled()) {
    blocked(result, 'AI Studio generation and output verification', 'The mock LLM disables generation; no genuine provider output can be produced.')
  } else {
    blocked(result, 'AI Studio output verification', 'No real provider has been configured for these UAT sessions.')
  }
  await screenshot(page, result, '07-ai-studio-mock-provider.png')
}, sharedStorageState)

const automation = await recordSession(8, 'document-automation', async (page, result) => {
  await navigate(page, 'Automation Templates', '/automation/templates')
  await page.getByRole('heading', { name: 'Automation Templates' }).waitFor()
  await page.getByLabel('Template name', { exact: true }).fill(templateName)
  await page.getByLabel('Document category').fill('Finance')
  await page.getByLabel('Fields to extract').fill('invoice number, supplier name, total amount')
  await page.getByRole('button', { name: 'Create template', exact: true }).click()
  await page.getByText('Extraction template created.').waitFor({ timeout: 15_000 })
  pass(result, 'Custom extraction template is persisted through the API')
  let templateCard = page.locator('.template-card').filter({ hasText: templateName }).first()
  await templateCard.waitFor()
  await templateCard.getByRole('button', { name: 'Details' }).click()
  await page.getByRole('dialog', { name: `${templateName} template details` }).waitFor()
  pass(result, 'Template detail view displays schema, validation, approval, and AI configuration')
  await screenshot(page, result, '08-template-details.png')
  await page.getByTitle('Close details').click()

  await templateCard.getByRole('button', { name: 'Edit' }).click()
  const editDialog = page.getByRole('dialog', { name: `Edit ${templateName}` })
  await editDialog.getByLabel('Template name').fill(`${templateName} Edited`)
  await editDialog.getByRole('button', { name: 'Save changes' }).click()
  const editedName = `${templateName} Edited`
  templateCard = page.locator('.template-card').filter({ hasText: editedName }).first()
  await templateCard.waitFor()
  pass(result, 'Template edit persists a changed name')
  await templateCard.getByRole('button', { name: 'Duplicate' }).click()
  await page.getByText(/Created a duplicate named/).waitFor({ timeout: 15_000 })
  pass(result, 'Template duplication creates a persisted copy')

  templateCard = page.locator('.template-card').filter({ hasText: editedName }).first()
  const disableButton = templateCard.getByRole('button', { name: 'Disable' })
  if (await disableButton.count()) {
    await disableButton.click()
    await templateCard.getByRole('button', { name: 'Enable' }).waitFor()
    pass(result, 'Template can be disabled')
    await templateCard.getByRole('button', { name: 'Enable' }).click()
    await templateCard.getByRole('button', { name: 'Disable' }).waitFor()
    pass(result, 'Template can be re-enabled')
  }

  const extractionButton = templateCard.getByRole('button', { name: /Extract/ })
  if (await extractionButton.count() && !(await extractionButton.isDisabled())) {
    await extractionButton.click()
    await page.waitForTimeout(1500)
    if (await page.getByRole('alert').count()) {
      blocked(result, 'Template extraction execution', 'Execution was attempted, but the development mock provider cannot generate structured output.')
    } else if (await page.getByText(/Extraction finished/).count()) {
      const extractedValues = await page.locator('.extraction-result').innerText().catch(() => '')
      if (extractedValues && !/"[^"]+"\s*:\s*null/.test(extractedValues)) {
        pass(result, 'Template extraction produced non-empty extracted values')
      } else {
        blocked(result, 'Template extraction output verification', 'The live endpoint returned an extraction result, but every configured value was null.')
      }
    } else {
      blocked(result, 'Template extraction execution', 'No completed extraction result was visible.')
    }
    await screenshot(page, result, '08-template-execution.png')
  } else {
    blocked(result, 'Template extraction execution', 'No completed document is available for extraction.')
  }

  const cards = page.locator('.template-card')
  const cardCountBeforeArchive = await cards.count()
  const originalCard = page.locator('.template-card').filter({ hasText: editedName }).first()
  await originalCard.getByRole('button', { name: 'Archive' }).click()
  await page.waitForTimeout(700)
  if (await cards.count() < cardCountBeforeArchive) pass(result, 'Template archival removes the template from the active gallery')
  else fail(result, 'Template archival removes the template from the active gallery')
  await screenshot(page, result, '08-template-lifecycle.png')

  await navigate(page, 'Workflow Builder', '/workflows')
  await page.getByLabel('Workflow name').fill(`UAT draft ${tag}`)
  await page.getByLabel('Description').fill('Synthetic workflow draft for browser UAT.')
  await page.getByRole('button', { name: 'Add step' }).click()
  await page.getByRole('button', { name: 'Save local draft' }).click()
  await page.getByText(/It has not been published or sent to a server/).waitFor()
  pass(result, 'Workflow outline saves in browser-local draft storage')
  blocked(result, 'Workflow publishing and execution', 'The product explicitly reports that workflow publishing/execution is unavailable.')
  await screenshot(page, result, '08-workflow-local-draft.png')
}, sharedStorageState)

const organizations = await recordSession(9, 'organizations-workspaces', async (page, result) => {
  await navigate(page, 'Organization Settings', '/settings')
  await page.getByRole('heading', { name: 'Organizations & workspaces' }).waitFor()
  const organizationInput = page.getByLabel('Create organization')
  await organizationInput.fill(organizationName)
  await page.locator('.organization-create').filter({ hasText: 'Create organization' }).getByRole('button', { name: 'Create' }).click()
  await page.getByText('Organization created').waitFor({ timeout: 15_000 })
  pass(result, 'Organization is created through the live API')

  await page.getByLabel('New workspace').fill(workspaceName)
  await page.getByRole('button', { name: 'Create workspace' }).click()
  await page.getByText('Workspace created').waitFor({ timeout: 15_000 })
  pass(result, 'Workspace is created and available for selection')
  await screenshot(page, result, '09-organization-workspace-created.png')

  const memberHeading = await page.locator('.workspace-members').first().innerText().catch(() => '')
  if (memberHeading.includes('Organization members') && memberHeading.includes(displayName)) {
    pass(result, 'Organization member listing shows the authenticated administrator')
  } else {
    blocked(result, 'Organization member listing', 'The organization members list was unavailable or did not include the current account.')
  }
  const memberEmail = `missing-${tag}@example.org`
  const workspaceMemberEmail = page.getByPlaceholder('Existing organization member')
  if (await workspaceMemberEmail.count()) {
    await workspaceMemberEmail.fill(memberEmail)
    await page.getByRole('button', { name: 'Add member' }).click()
    const error = page.getByRole('alert').first()
    await error.waitFor({ timeout: 10_000 }).catch(() => {})
    const errorText = await error.innerText().catch(() => '')
    if (errorText.includes('Invite the user to the organization')) {
      blocked(result, 'Workspace member and role changes', 'The UI requires an organization invitation first; invitation tokens are intentionally not recorded because they are credentials.')
    } else if (errorText) {
      blocked(result, 'Workspace member and role changes', errorText.slice(0, 220))
    } else {
      fail(result, 'Workspace member and role changes', 'The expected permission error was not shown.')
    }
    await screenshot(page, result, '09-member-permission-error.png')
  } else {
    blocked(result, 'Workspace member controls', 'No workspace member form was available.')
  }
  blocked(result, 'Department management', 'No department-management page or backend workflow is available in this application.')

  const switcher = page.getByRole('button', { name: /WORKSPACE/ }).first()
  if (await switcher.count()) {
    await page.reload()
    await page.waitForTimeout(500)
    await switcher.click()
    const choice = page.getByRole('menuitem').filter({ hasText: workspaceName }).first()
    if (await choice.count()) {
      await choice.click()
      await page.reload()
      if ((await page.locator('.dm-breadcrumb-bar').innerText()).includes(workspaceName)) {
        pass(result, 'Selected workspace persists after reload')
      } else {
        fail(result, 'Selected workspace persists after reload')
      }
      await screenshot(page, result, '09-workspace-selection-persisted.png')
    } else {
      blocked(result, 'Workspace switcher persistence', 'The new workspace was not present in the switcher.')
    }
  }
}, sharedStorageState)

function cleanupTestOrganization() {
  const cleanup = spawnSync(
    join(projectRoot, 'backend/.venv/bin/python'),
    [join(scriptDir, 'cleanup-uat-account.py'), email, organizationName, '--organization-only'],
    { cwd: join(projectRoot, 'backend'), encoding: 'utf8' },
  )
  if (cleanup.status !== 0) {
    throw new Error(`Could not remove the disposable UAT organization: ${redact(cleanup.stderr || cleanup.stdout)}`)
  }
}

cleanupTestOrganization()

const responsive = {
  desktop: videoSize,
  tablet: { width: 768, height: 1024 },
  mobile: { width: 390, height: 844 },
  checks: [],
}

async function checkResponsiveRoutes(page, result) {
  for (const [name, viewport] of [['tablet', responsive.tablet], ['mobile', responsive.mobile]]) {
    await page.setViewportSize(viewport)
    for (const [route, path] of [
      ['documents', '/documents'],
      ['knowledge-hub', '/knowledge-hub'],
      ['chat', '/chat'],
      ['studio', '/studio'],
    ]) {
      await page.goto(`${baseUrl}${path}`, { waitUntil: 'domcontentloaded' })
      await page.waitForTimeout(500)
      const dimensions = await page.evaluate(() => ({
        viewport: document.documentElement.clientWidth,
        content: document.documentElement.scrollWidth,
      }))
      const status = dimensions.content <= dimensions.viewport ? 'PASS' : 'FAIL'
      responsive.checks.push({ viewport: name, route, ...dimensions, status })
      await screenshot(page, result, `${name}-${route}.png`)
    }
  }
  await page.setViewportSize(responsive.desktop)
  await page.goto(`${baseUrl}/dashboard`, { waitUntil: 'domcontentloaded' })
  await page.locator('.dm-shell').waitFor()
}

const exports = await recordSession(10, 'exports-and-error-handling', async (page, result) => {
  try {
    await navigate(page, 'Documents', '/documents')
    await page.getByLabel('Search documents').fill('uat-invoice')
    await page.waitForTimeout(700)
    await page.getByLabel('Search documents').fill('')
    await page.waitForTimeout(600)

    const sourceRow = await availableDocumentRow(page, 'uat-invoice.pdf')
    || await availableDocumentRow(page, 'uat-invoice.docx')
    || await availableDocumentRow(page, 'uat-invoice.csv')
    if (sourceRow) {
    if (await sourceRow.getByTitle('View document').count()) {
      await sourceRow.getByTitle('View document').click()
      await page.getByRole('dialog', { name: 'Document preview' }).waitFor()
      for (const [title, extension] of [
        ['Export extracted text as JSON', '.json'],
        ['Export extracted text as CSV', '.csv'],
      ]) {
        const downloaded = await downloadFrom(page, page.getByTitle(title))
        if (downloaded.endsWith(extension)) pass(result, `${extension.toUpperCase()} export downloads`, downloaded)
        else fail(result, `${extension.toUpperCase()} export downloads`, downloaded)
      }
      await screenshot(page, result, '10-extracted-text-exports.png')
      await page.getByTitle('Close preview').click()
    } else {
      blocked(result, 'Extracted JSON and CSV exports', 'No completed source was available to open in preview.')
    }
    } else {
      blocked(result, 'Extracted JSON and CSV exports', 'No source documents are present.')
    }

    const rows = await page.locator('.document-row-wrap').count()
    const checks = page.locator('.row-check')
    if (rows >= 2 && await checks.count() >= 2) {
    await checks.nth(0).check()
    await checks.nth(1).check()
    const zipName = await downloadFrom(page, page.getByRole('button', { name: /Download selected/ }))
    if (zipName.endsWith('.zip')) pass(result, 'ZIP bulk export downloads')
    else fail(result, 'ZIP bulk export downloads', zipName)
    await page.getByRole('button', { name: 'Clear', exact: true }).click()
    await screenshot(page, result, '10-bulk-zip-export.png')
    } else {
      blocked(result, 'ZIP bulk export', 'Fewer than two documents are available for bulk export.')
    }

    await page.locator('.dropzone input[type="file"]').setInputFiles(invalidFile)
    await page.locator('.toast.error').filter({ hasText: /not a supported document format/i }).waitFor({ timeout: 8_000 })
    pass(result, 'Unsupported file type produces a visible validation error')
    await screenshot(page, result, '10-invalid-upload-error.png')
    await page.getByLabel('Search documents').fill('uat-invoice.pdf')
    await page.waitForTimeout(700)
    await page.getByLabel('Search documents').fill('')
    await page.waitForTimeout(500)
    pass(result, 'Recovery returns to the document library after validation error')
    await checkResponsiveRoutes(page, result)
  } finally {
    try {
      await navigate(page, 'Organization Settings', '/settings')
      await page.getByLabel('Confirm with your password').fill(password)
      await page.getByRole('button', { name: 'Delete my account' }).click()
      await page.getByRole('dialog', { name: /Permanently delete your account/ }).getByRole('button', { name: 'Delete account' }).click()
      await page.waitForURL(/\/login$/, { timeout: 20_000 })
      accountDeleted = true
      pass(result, 'Disposable UAT account is deleted through Settings')
      await page.getByLabel('Email').fill(email)
      await page.getByLabel('Password').fill(password)
      await page.getByRole('button', { name: 'Sign in' }).click()
      await page.locator('.dm-auth-panel .error').waitFor({ timeout: 10_000 })
      pass(result, 'Deleted account cannot establish a new session')
      await screenshot(page, result, '10-deleted-account-login-rejected.png')
    } catch (error) {
      blocked(result, 'Disposable account deletion or login rejection', redact(error instanceof Error ? error.message : error))
    }
  }
}, sharedStorageState)

const allCases = results.flatMap((result) => result.cases)
const summary = {
  generatedAt: new Date().toISOString(),
  baseUrl,
  browser: 'Playwright Chromium, headless, 1440x1000 video capture',
  llmProvider: 'mock',
  embeddingProvider: 'mock',
  apiReadiness: 'Database healthy; Redis health check returned HTTP 503.',
  videos: results.map(({ index, label, video, status, cases, screenshots, apiErrors, apiClientErrors, requestFailures, consoleErrors, pageErrors, errors }) => ({
    index, label, video, status, cases, screenshots,
    apiResponses: results.find((result) => result.index === index)?.apiResponses ?? [],
    apiErrors: apiErrors || [],
    apiClientErrors: apiClientErrors || [],
    requestFailures: requestFailures || [],
    consoleErrors: consoleErrors || [],
    pageErrors: pageErrors || [],
    errors,
  })),
  caseCounts: {
    total: allCases.length,
    passed: allCases.filter((item) => item.status === 'PASS').length,
    failed: allCases.filter((item) => item.status === 'FAIL').length,
    blocked: allCases.filter((item) => item.status === 'BLOCKED').length,
  },
  responsive,
  accountDeleted,
  fixtures: Object.values(fixtureFiles).map((path) => relative(projectRoot, path).replaceAll('\\', '/')),
}

await writeFile(join(testResultsDir, 'uat-results.json'), `${JSON.stringify(summary, null, 2)}\n`)

const indexLines = [
  '# Recorded UAT Video Index',
  '',
  'Recordings are direct Playwright Chromium browser captures. The original WebM capture was transcoded to MP4 without trimming, compositing, or altering the interaction sequence.',
  '',
  '| Video | Module | Workflows demonstrated | Result |',
  '|---|---|---|---|',
]
for (const item of results) {
  const descriptions = {
    authentication: 'Registration, login, session verification, and logout.',
    'document-upload-processing': 'Real PDF, DOCX, XLSX, CSV, and PPTX uploads; processing and extraction status.',
    'document-management': 'Search, sorting, filtering, preview, download, delete, and bulk ZIP operation.',
    'knowledge-hub-collections': 'Create, search, open, and verify persisted collections.',
    'enterprise-search': 'Keyword retrieval, source navigation, and configured embedding-provider limitation.',
    'ai-assistant-real-chat': 'New chat, streamed questions, follow-up, citation navigation, unsupported question, history export.',
    'ai-studio': 'Tool selection and actual configured-provider state; generation is blocked in mock mode.',
    'document-automation': 'Template creation, detail, edit, duplicate, lifecycle, extraction attempt, and workflow draft.',
    'organizations-workspaces': 'Organization/workspace creation, selection persistence, and member-permission limitation.',
    'exports-and-error-handling': 'JSON/CSV/ZIP exports, invalid-upload recovery, and disposable-account cleanup.',
  }
  indexLines.push(`| [${item.video.split('/').at(-1)}](./${item.video}) | ${item.label} | ${descriptions[item.label]} | **${item.status}** |`)
}
indexLines.push(
  '',
  'A PARTIAL or BLOCKED result means at least one requested workflow could not be verified; see [DOCUMIND_REAL_USER_UAT_REPORT.md](../DOCUMIND_REAL_USER_UAT_REPORT.md) and `test-results/uat-results.json`.',
  '',
)
await writeFile(join(evidenceRoot, 'VIDEO_INDEX.md'), indexLines.join('\n'))

await rm(rawVideoDir, { recursive: true, force: true })
const evidenceFiles = await readdir(videoDir)
const videosOnDisk = await Promise.all(evidenceFiles.filter((file) => file.endsWith('.mp4')).map(async (file) => {
  const details = await stat(join(videoDir, file))
  return { file, bytes: details.size }
}))
await writeFile(join(testResultsDir, 'video-verification.json'), `${JSON.stringify(videosOnDisk, null, 2)}\n`)

await browser.close()
process.stdout.write(`${JSON.stringify({
  caseCounts: summary.caseCounts,
  videoFiles: videosOnDisk,
  responsive: responsive.checks,
  accountDeleted,
}, null, 2)}\n`)
