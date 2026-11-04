// Part of the APK.audio project — http://APK.audio — made by Anthony Kuzub
// MIT Licence. Free, for everyone, for ever. Full text in LICENSE at the root.
// THE ONE TABLE (ROAD-3494): the HUI CSV state inspector is an APKTable
// (vendor/apk-table, held to /FrontEnd/shared by check.sh webshared), so any
// script reaches it as APKTable.get('midi-csv-state'). Row 0 of the matrix is
// the header; the table is redrawn in place (setRows) on every poll or bus
// message, so a filter typed into it survives the 500 ms refresh.
function csvStateTable(host) {
  let header = null;
  let handle = null;
  return {
    show(matrix) {
      if (!matrix || !matrix.length) return handle;
      const head = matrix[0].map(String);
      const rows = matrix.slice(1).map((r) => Object.fromEntries(head.map((h, i) => ['c' + i, r[i] ?? ''])));
      if (!handle || head.join('\u0001') !== header) {
        header = head.join('\u0001');
        handle = APKTable.create(host, {
          id: 'midi-csv-state',
          editable: false,
          searchPlaceholder: 'Filter rows (e.g. lcd_line)',
          columns: head.map((h, i) => ({ key: 'c' + i, label: h, mono: true })),
          rows,
        });
      } else {
        handle.setRows(rows);
      }
      return handle;
    },
  };
}
