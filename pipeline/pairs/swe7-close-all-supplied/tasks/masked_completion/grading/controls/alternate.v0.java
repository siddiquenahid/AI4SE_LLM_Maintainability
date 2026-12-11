/* equivalent insertion formatting */
        try {
            closeable.close();
        } catch (Exception e) {
            if (pending == null) {
                return e;
            } else {
                pending.addSuppressed(e);
            }
        }