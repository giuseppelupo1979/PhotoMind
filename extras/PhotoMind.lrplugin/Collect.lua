local catalog = import 'LrApplication'.activeCatalog()
local dialogs = import 'LrDialogs'
local tasks = import 'LrTasks'
local fileUtils = import 'LrFileUtils'

-- TSV from Python csv.writer may quote paths containing tabs, line breaks or quotes.
local function parseTSV(text)
    local rows, row, field, quoted = {}, {}, {}, false
    local i = 1
    while i <= #text do
        local c = text:sub(i, i)
        if c == '"' and quoted and text:sub(i + 1, i + 1) == '"' then
            field[#field + 1] = '"'
            i = i + 1
        elseif c == '"' and (quoted or #field == 0) then
            quoted = not quoted
        elseif not quoted and (c == '\t' or c == '\n') then
            row[#row + 1] = table.concat(field)
            field = {}
            if c == '\n' then
                rows[#rows + 1] = row
                row = {}
            end
        elseif quoted or c ~= '\r' then
            field[#field + 1] = c
        end
        i = i + 1
    end
    if #field > 0 or #row > 0 then
        row[#row + 1] = table.concat(field)
        rows[#rows + 1] = row
    end
    return rows
end

tasks.startAsyncTask(function()
    local files = dialogs.runOpenPanel { title = 'Sequenza PhotoMind', canChooseFiles = true,
        canChooseDirectories = false, allowsMultipleSelection = false, fileTypes = { 'tsv' } }
    if not files or not files[1] then return end
    local rows = parseTSV(fileUtils.readFile(files[1]))
    if not rows[1] or rows[1][1] ~= 'ordine' or rows[1][2] ~= 'originale' then
        dialogs.message('PhotoMind', 'Scegli un TSV esportato dal tavolo di editing.')
        return
    end
    local photos, missing = {}, 0
    for i = 2, #rows do
        local photo = rows[i][2] and catalog:findPhotoByPath(rows[i][2])
        if photo then photos[#photos + 1] = photo else missing = missing + 1 end
    end
    if #photos == 0 then
        dialogs.message('PhotoMind', 'Nessun originale presente nel catalogo aperto.')
        return
    end
    local confirm = dialogs.confirm('Crea raccolta PhotoMind',
        #photos .. ' foto presenti. ' .. missing .. ' assenti. Il TSV conserva la sequenza numerata.', 'Crea raccolta')
    if confirm ~= 'ok' then return end
    local name = 'PhotoMind ' .. os.date('%Y-%m-%d %H-%M-%S')
    catalog:withWriteAccessDo('Crea raccolta PhotoMind', function()
        local collection = catalog:createCollection(name, nil, false)
        collection:addPhotos(photos)
    end)
    dialogs.message('PhotoMind', 'Raccolta creata: ' .. name .. '. Verifica l’ordine con il TSV.')
end)
