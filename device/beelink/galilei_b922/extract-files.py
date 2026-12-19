#!/usr/bin/env -S PYTHONPATH=../../../tools/extract-utils python3
#
# SPDX-FileCopyrightText: The LineageOS Project
# SPDX-License-Identifier: Apache-2.0
#

from extract_utils.main import (
    ExtractUtils,
    ExtractUtilsModule,
)


# Factory images are generated locally after extraction. Registering them
# with extract-utils would add mandatory radio dependencies to normal OTAs.
module = ExtractUtilsModule(
    'galilei_b922',
    'beelink',
    namespace_imports=['vendor/amlogic/g12-common'],
)

if __name__ == '__main__':
    # The manifest already provides vendor/amlogic/g12-common.
    utils = ExtractUtils.device(module)
    utils.run()
