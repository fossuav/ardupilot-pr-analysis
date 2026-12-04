import csv, sys
rows = list(csv.DictReader(open(sys.argv[1])))
for r in rows:
    for k in r:
        if k != 'tag':
            r[k] = int(r[k])
peak_row = max(rows, key=lambda r: r['intpeak'])
print(f"{len(rows)} reports; overall peak {rows[-1]['peak']} B; largest interval peak {peak_row['intpeak']} B at report {peak_row['n']} (line {peak_row['line']})")
print("total in use at reports: first %d, max %d, last %d" % (rows[0]['total'], max(r['total'] for r in rows), rows[-1]['total']))
print("\nprogress (every ~8th report):")
print("  n   line   total intpeak   str(n/bytes)     hkeys/bytes   htable  protos(n/bytes)  open(n/bytes)  ud   thread strt  buff dyd  rest")
for r in rows[::max(1, len(rows)//10)] + [peak_row, rows[-1]]:
    print("%3d %6d %7d %7d %5d/%7d %5d/%7d %7d %4d/%7d %3d/%6d %6d %6d %5d %5d %4d %5d" % (
        r['n'], r['line'], r['total'], r['intpeak'], r['nstr'], r['bstr'], r['hkeys'], r['hkeybytes'], r['hbytes'],
        r['nproto'], r['bproto'], r['nopen'], r['openb'], r['bud'], r['bth'], r['strt'], r['buff'], r['dyd'], r['rest']))
